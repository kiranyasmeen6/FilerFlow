import { Panel } from '../components/ui'

const FAQ = [
  ['What is a tax year?', 'In Pakistan a tax year runs from 1 July to 30 June. Tax Year 2026 means 1 July 2025 to 30 June 2026. Open one workspace for each year you want to file.'],
  ['Which documents can I upload?', 'Salary slips, salary certificates, bank statements from any bank or wallet (HBL, UBL, MCB, Meezan, Alfalah, JazzCash, Easypaisa and others), withholding tax certificates, utility bills, receipts and invoices. Files can be photos (JPG, PNG), PDFs, Word, Excel or CSV, up to 10 MB each.'],
  ['How do I take a good photo of a document?', 'Place the paper on a dark, flat surface in good light. Hold the phone straight above it so the whole page fits, and make sure the text is sharp. Avoid shadows and flash glare.'],
  ['My bank statement PDF has a password.', 'Open it with its password on your phone or computer, choose Print and then "Save as PDF", and upload the new copy.'],
  ['Why do I need to check the values?', 'FilerFlow reads documents automatically, but reading can make mistakes, especially with photos. You stay in control: confirm each value, fix it, or mark it as not needed.'],
  ['What do High / Medium / Low mean?', 'How sure FilerFlow is that it read the value correctly. Look more carefully at Medium and Low values.'],
  ['Is my data safe?', 'Each file is encrypted with AES-256 before it is stored and is given a SHA-256 fingerprint. "Check file is unchanged" proves the stored file is exactly what you uploaded. Only you can see your documents.'],
  ['Does FilerFlow file my return with FBR?', 'No. FilerFlow prepares the figures. You enter and submit them yourself on the official IRIS portal. Tax calculation and the IRIS-ready summary come in the next release.'],
]

export default function Help() {
  return (
    <>
      <div className="page-title"><h1>Help & Guide</h1><span className="crumb">Home › Help</span></div>
      <Panel title="Frequently asked questions">
        {FAQ.map(([q, a]) => (
          <details key={q} className="faq"><summary>{q}</summary><p>{a}</p></details>
        ))}
      </Panel>
    </>
  )
}
