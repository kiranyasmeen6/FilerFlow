"""Upload validation: detect the real file type from its bytes, not its name."""
import io
import zipfile

ALLOWED = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "tiff": "image/tiff",
    "bmp": "image/bmp",
    "webp": "image/webp",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
}
ACCEPT_HINT = "PDF, JPG, PNG, TIFF, BMP, WEBP, Word (.docx), Excel (.xlsx) or CSV"


def detect_kind(data: bytes, filename: str) -> str | None:
    head = data[:16]
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if head.startswith(b"BM"):
        return "bmp"
    if head[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"PK\x03\x04"):
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        except zipfile.BadZipFile:
            return None
        if any(n.startswith("word/") for n in names):
            return "docx"
        if any(n.startswith("xl/") for n in names):
            return "xlsx"
        return None
    if filename.lower().endswith((".csv", ".txt")) and b"\x00" not in data[:4096]:
        try:
            data[:65536].decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                data[:65536].decode("cp1252")
            except UnicodeDecodeError:
                return None
        return "csv"
    return None
