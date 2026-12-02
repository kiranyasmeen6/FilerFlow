"""Turn any supported file into text lines (and table rows where available).

- Text PDFs: text layer via pdfplumber (fast, exact).
- Scanned PDFs and images: OpenCV clean-up (grey, upscale, deskew, threshold) + Tesseract OCR.
- Word (.docx), Excel (.xlsx) and CSV: read directly, no OCR needed.
"""
import csv
import io
import os
import shutil
import threading
from dataclasses import dataclass, field
from datetime import date, datetime

import cv2
import numpy as np
import pytesseract
from PIL import Image

from ..config import get_settings

settings = get_settings()

# Tesseract uses OpenMP; several copies running at once with many threads each can slow to a crawl.
# One thread per process plus one OCR job at a time keeps it fast and predictable.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
OCR_LOCK = threading.Lock()
OCR_TIMEOUT_SECONDS = 180


class ExtractionError(Exception):
    """A problem the taxpayer can fix (e.g. password-protected PDF)."""


@dataclass
class ReadResult:
    lines: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)  # table rows when the source has real tables
    method: str = ""
    pages: int = 1
    confidence: float = 0.0  # 0..1

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


# ------------------------------------------------------------------ tesseract setup
def _configure_tesseract():
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        return
    if shutil.which("tesseract"):
        return
    for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
              "/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract"):
        if os.path.exists(p):
            pytesseract.pytesseract.tesseract_cmd = p
            return


_configure_tesseract()


def tesseract_version() -> str | None:
    try:
        return str(pytesseract.get_tesseract_version())
    except Exception:
        return None


# ------------------------------------------------------------------ image OCR
def _to_gray(img: np.ndarray) -> np.ndarray:
    if img.ndim == 3:
        if img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def _deskew(gray: np.ndarray) -> np.ndarray:
    inv = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(inv > 0))
    if len(coords) < 500:
        return gray
    angle = cv2.minAreaRect(coords.astype(np.float32))[-1]
    # OpenCV >= 4.5 returns angles in (0, 90]; map to a small correction around 0
    if angle > 45:
        angle -= 90
    if abs(angle) < 0.5 or abs(angle) > 15:
        return gray
    h, w = gray.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(gray, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _fix_orientation(gray: np.ndarray) -> np.ndarray:
    """Rotate photos taken sideways or upside down (uses Tesseract's orientation detection)."""
    try:
        osd = pytesseract.image_to_osd(gray, config="--psm 0", output_type=pytesseract.Output.DICT, timeout=60)
        rotate = int(osd.get("rotate", 0))
        if osd.get("orientation_conf", 0) >= 2 and rotate in (90, 180, 270):
            code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[rotate]
            return cv2.rotate(gray, code)
    except Exception:
        pass
    return gray


def preprocess(img: np.ndarray) -> list[np.ndarray]:
    """Return candidate clean images (Otsu and adaptive threshold)."""
    gray = _to_gray(img)
    h, w = gray.shape
    longest = max(h, w)
    if longest < 2000:  # small photos/scans: upscale so characters are ~30px tall
        scale = min(2000 / longest, 3.0)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    elif longest > 4500:
        scale = 4500 / longest
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = _fix_orientation(gray)
    gray = _deskew(gray)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    adaptive = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    return [otsu, adaptive]


def _ocr_lines(img: np.ndarray) -> tuple[list[str], float]:
    data = pytesseract.image_to_data(
        img, config="--oem 3 --psm 6 -c preserve_interword_spaces=1", output_type=pytesseract.Output.DICT,
        timeout=OCR_TIMEOUT_SECONDS)
    groups: dict[tuple, list[tuple[int, int, int, str]]] = {}
    confs = []
    for i, word in enumerate(data["text"]):
        word = (word or "").strip()
        if not word:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        groups.setdefault(key, []).append((data["left"][i], data["width"][i], data["height"][i], word))
        c = float(data["conf"][i])
        if c >= 0:
            confs.append(c)
    lines = []
    for key in sorted(groups):
        words = sorted(groups[key])
        out, prev_end = "", None
        for left, width, height, word in words:
            if prev_end is not None:
                # a wide gap means a new column: keep it visible as 3 spaces
                out += "   " if left - prev_end > max(height, 12) * 1.2 else " "
            out += word
            prev_end = left + width
        lines.append(out)
    conf = (sum(confs) / len(confs) / 100) if confs else 0.0
    return lines, conf


def ocr_image(img: np.ndarray) -> tuple[list[str], float]:
    best_lines, best_conf = [], -1.0
    for candidate in preprocess(img):
        lines, conf = _ocr_lines(candidate)
        score = conf * min(1.0, sum(len(l) for l in lines) / 200)  # prefer confident AND complete reads
        if score > best_conf:
            best_lines, best_conf, real_conf = lines, score, conf
        if conf >= 0.85:
            break
    return best_lines, max(real_conf, 0.0) if best_lines else 0.0


def decode_image(data: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:  # some TIFF/WEBP variants: fall back to Pillow
        try:
            pil = Image.open(io.BytesIO(data))
            pil.seek(0)
            img = cv2.cvtColor(np.array(pil.convert("RGB")), cv2.COLOR_RGB2BGR)
        except Exception:
            raise ExtractionError("The image could not be opened. Please upload a clear JPG or PNG.")
    if img.dtype != np.uint8:
        img = cv2.convertScaleAbs(img, alpha=255.0 / max(float(img.max()), 1.0))
    return img


# ------------------------------------------------------------------ PDF
def read_pdf(data: bytes) -> ReadResult:
    import pdfplumber
    import pypdfium2 as pdfium

    try:
        pdf = pdfplumber.open(io.BytesIO(data))
        page_count = len(pdf.pages)
    except Exception as e:
        if "password" in str(e).lower() or "encrypt" in str(e).lower() or e.__class__.__name__ == "PdfminerException":
            raise ExtractionError(
                "This PDF is password-protected. Open it with its password, choose Print > Save as PDF, "
                "and upload the new copy.")
        raise ExtractionError("This PDF could not be opened. It may be damaged.")

    res = ReadResult(method="pdf-text", pages=page_count)
    max_pages = settings.ocr_max_pdf_pages
    confs, ocr_used = [], False
    rendered = None
    with pdf:
        for i, page in enumerate(pdf.pages[:max_pages]):
            text = page.extract_text() or ""
            if len(text.strip()) >= 25:
                res.lines.extend(text.splitlines())
                confs.append(0.98)
                try:
                    for table in page.extract_tables():
                        for row in table:
                            cells = [(c or "").replace("\n", " ").strip() for c in row]
                            if any(cells):
                                res.rows.append(cells)
                except Exception:
                    pass
            else:  # scanned page: render at 300 dpi and OCR
                ocr_used = True
                if rendered is None:
                    rendered = pdfium.PdfDocument(data)
                pil = rendered[i].render(scale=300 / 72).to_pil().convert("RGB")
                lines, conf = ocr_image(cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR))
                res.lines.extend(lines)
                confs.append(conf)
    if rendered is not None:
        rendered.close()
    if ocr_used:
        res.method = "pdf-ocr" if all(c < 0.98 for c in confs) else "pdf-mixed"
    res.confidence = sum(confs) / len(confs) if confs else 0.0
    return res


# ------------------------------------------------------------------ office / csv
def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, float):
        return f"{v:,.2f}"
    return str(v).replace("\n", " ").strip()


def _rows_to_result(rows: list[list[str]], method: str) -> ReadResult:
    rows = [r for r in rows if any(c for c in r)]
    lines = ["   ".join(c for c in r if c) for r in rows]
    return ReadResult(lines=lines, rows=rows, method=method, confidence=0.99)


def read_docx(data: bytes) -> ReadResult:
    import docx
    d = docx.Document(io.BytesIO(data))
    res = ReadResult(method="docx", confidence=0.99)
    res.lines = [p.text for p in d.paragraphs if p.text.strip()]
    for t in d.tables:
        for r in t.rows:
            cells = [c.text.replace("\n", " ").strip() for c in r.cells]
            # merged cells repeat their text; drop consecutive duplicates
            dedup = [c for i, c in enumerate(cells) if i == 0 or c != cells[i - 1]]
            res.rows.append(dedup)
            res.lines.append("   ".join(c for c in dedup if c))
    return res


def read_xlsx(data: bytes) -> ReadResult:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    rows = []
    for ws in wb.worksheets:
        for i, r in enumerate(ws.iter_rows(values_only=True)):
            if i > 5000:
                break
            rows.append([_cell(v) for v in r])
    return _rows_to_result(rows, "xlsx")


def read_csv(data: bytes) -> ReadResult:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), dialect)]
    return _rows_to_result(rows[:5000], "csv")


def extract_text(data: bytes, mime_type: str) -> ReadResult:
    with OCR_LOCK:  # one document at a time; others wait in PROCESSING
        try:
            return _extract_text(data, mime_type)
        except pytesseract.TesseractNotFoundError:
            raise ExtractionError("The OCR engine (Tesseract) is not installed on the server, so scanned "
                                  "documents and photos cannot be read yet.")
        except RuntimeError as e:
            if "timeout" in str(e).lower():
                raise ExtractionError("Reading this document took too long. Try a smaller or clearer file.")
            raise


def _extract_text(data: bytes, mime_type: str) -> ReadResult:
    if mime_type == "application/pdf":
        res = read_pdf(data)
    elif mime_type.startswith("image/"):
        lines, conf = ocr_image(decode_image(data))
        res = ReadResult(lines=lines, method="image-ocr", confidence=conf)
    elif "wordprocessingml" in mime_type:
        res = read_docx(data)
    elif "spreadsheetml" in mime_type:
        res = read_xlsx(data)
    elif mime_type == "text/csv":
        res = read_csv(data)
    else:
        raise ExtractionError("Unsupported file type.")
    res.lines = [" ".join(l.split("\t")).rstrip() for l in res.lines if l and l.strip()]
    return res
