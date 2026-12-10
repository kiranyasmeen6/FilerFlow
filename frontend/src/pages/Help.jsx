import { Panel } from '../components/ui'
import { useLang } from '../i18n'

const FAQ = [
  ['What is a tax year?', 'In Pakistan a tax year runs from 1 July to 30 June. Tax Year 2026 means 1 July 2025 to 30 June 2026. Open one workspace for each year you want to file.',
    'ٹیکس سال کیا ہے؟', 'پاکستان میں ٹیکس سال یکم جولائی سے 30 جون تک ہوتا ہے۔ ٹیکس سال 2026 کا مطلب ہے یکم جولائی 2025 سے 30 جون 2026۔ جس سال کی ریٹرن جمع کرانی ہو، اس کا الگ ورک اسپیس کھولیں۔'],
  ['Which documents can I upload?', 'Salary slips, salary certificates, bank statements from any bank or wallet (HBL, UBL, MCB, Meezan, Alfalah, JazzCash, Easypaisa and others), withholding tax certificates, utility bills, receipts and invoices. Files can be photos (JPG, PNG), PDFs, Word, Excel or CSV, up to 10 MB each.',
    'میں کون سی دستاویزات اپ لوڈ کر سکتا ہوں؟', 'تنخواہ کی سلپس، تنخواہ کا سرٹیفکیٹ، کسی بھی بینک یا والٹ کی اسٹیٹمنٹ (HBL، UBL، MCB، میزان، الفلاح، جاز کیش، ایزی پیسہ وغیرہ)، ودہولڈنگ ٹیکس سرٹیفکیٹ، بجلی گیس کے بل، رسیدیں اور انوائس۔ تصویر (JPG، PNG)، PDF، ورڈ، ایکسل یا CSV، ہر فائل 10 MB تک۔'],
  ['How do I take a good photo of a document?', 'Place the paper on a dark, flat surface in good light. Hold the phone straight above it so the whole page fits, and make sure the text is sharp. Avoid shadows and flash glare.',
    'دستاویز کی اچھی تصویر کیسے لوں؟', 'کاغذ کو اچھی روشنی میں کسی گہرے رنگ کی ہموار سطح پر رکھیں۔ فون کو سیدھا اوپر رکھیں تاکہ پورا صفحہ آ جائے اور تحریر صاف ہو۔ سائے اور فلیش کی چمک سے بچیں۔'],
  ['My bank statement PDF has a password.', 'Open it with its password on your phone or computer, choose Print and then "Save as PDF", and upload the new copy.',
    'میری بینک اسٹیٹمنٹ کی PDF پر پاس ورڈ ہے۔', 'اسے اپنے فون یا کمپیوٹر پر پاس ورڈ سے کھولیں، Print اور پھر "Save as PDF" منتخب کریں، اور نئی کاپی اپ لوڈ کریں۔'],
  ['Do I have to check the values?', 'No. FilerFlow uses every value it reads. If it was unsure about a document, it marks it "worth a look" so you can open it and check, but you don\'t have to.',
    'کیا مجھے رقوم چیک کرنا ضروری ہے؟', 'نہیں۔ فائلر فلو ہر پڑھی ہوئی رقم خود استعمال کرتا ہے۔ اگر کسی دستاویز پر اسے یقین نہ ہو تو اس پر "دیکھ لیں" لکھ دیتا ہے، آپ چاہیں تو کھول کر دیکھ لیں۔'],
  ['Is my data safe?', 'Each file is encrypted with AES-256 before it is stored and is given a SHA-256 fingerprint. Only you can see your documents. You are logged out automatically after 15 minutes without activity.',
    'کیا میرا ڈیٹا محفوظ ہے؟', 'ہر فائل محفوظ کرنے سے پہلے AES-256 سے انکرپٹ کی جاتی ہے اور اس کا SHA-256 فنگر پرنٹ بنتا ہے۔ آپ کی دستاویزات صرف آپ دیکھ سکتے ہیں۔ 15 منٹ تک کوئی سرگرمی نہ ہو تو آپ خود بخود لاگ آؤٹ ہو جاتے ہیں۔'],
  ['Does FilerFlow file my return with FBR?', 'No. FilerFlow prepares Form 114(1) and the wealth statement laid out like IRIS. You type the values into the official IRIS portal and submit them yourself.',
    'کیا فائلر فلو میری ریٹرن FBR میں جمع کراتا ہے؟', 'نہیں۔ فائلر فلو IRIS جیسا فارم 114(1) اور ویلتھ اسٹیٹمنٹ تیار کرتا ہے۔ رقوم آپ خود سرکاری IRIS پورٹل پر لکھ کر جمع کراتے ہیں۔'],
  ['Can I use FilerFlow in Urdu?', 'Yes. Press اردو at the top of any page. Press English to switch back. Your choice is remembered on this computer.',
    'کیا میں فائلر فلو اردو میں استعمال کر سکتا ہوں؟', 'جی ہاں۔ کسی بھی صفحے کے اوپر "اردو" دبائیں۔ واپس انگریزی کے لیے "English" دبائیں۔ آپ کا انتخاب اس کمپیوٹر پر یاد رکھا جاتا ہے۔'],
]

export default function Help() {
  const { t } = useLang()
  return (
    <>
      <div className="page-title"><h1>{t('Help & Guide', 'مدد اور رہنمائی')}</h1><span className="crumb">{t('Home › Help', 'ہوم › مدد')}</span></div>
      <Panel title={t('Frequently asked questions', 'عام سوالات')}>
        {FAQ.map(([q, a, qu, au]) => (
          <details key={q} className="faq"><summary>{t(q, qu)}</summary><p>{t(a, au)}</p></details>
        ))}
      </Panel>
    </>
  )
}
