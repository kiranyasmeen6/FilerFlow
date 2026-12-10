import { useState } from 'react'

// Return 114(1) / Wealth Statement 116 laid out like IRIS: left menu groups, pages, dark-header tables with codes.
export const rs = (v) => (v === null || v === undefined || v === '' ? '' : Number(v).toLocaleString('en-PK', { maximumFractionDigits: 0 }))

export const IRIS_MENU = [
  { group: 'Employment', pages: [['salary', 'Salary'], ['taxdeductions', 'Tax Deductions']] },
  { group: 'Tax Chargeable / Payments', pages: [['allowances', 'Allowances, Reductions and Credits'], ['withholding', 'Withholding Tax'], ['computations', 'Computations']] },
  { group: '116 - Wealth Statement', pages: [['assets', 'Personal Assets / Liabilities'], ['reconciliation', 'Reconciliation of Net Assets']] },
]

// Returns prepared before the IRIS layout (old format) are shown as simple pages.
export function normaliseForm(form) {
  if (!form) return []
  if (form.every((p) => p.blocks)) return form
  return form.map((s) => ({
    id: s.id, group: 'Return 114(1)', title: s.title,
    blocks: [{
      title: s.title,
      columns: s.with_split ? ['Total Amount', 'Exempt from Tax', 'Taxable Amount'] : ['Amount'],
      rows: s.rows.map((r) => ({ ...r, values: s.with_split ? [r.amount, r.exempt ?? '0', r.taxable ?? r.amount] : [r.amount] })),
    }],
  }))
}

function CopyBtn({ value }) {
  const [done, setDone] = useState(false)
  if (value === null || value === undefined) return null
  const copy = async () => {
    try { await navigator.clipboard.writeText(String(Math.round(Number(value) || 0))); setDone(true); setTimeout(() => setDone(false), 1200) } catch { /* not allowed */ }
  }
  return <button type="button" className="copy-btn no-print" onClick={copy} title="Copy the number to paste in IRIS">{done ? '✓' : '⧉'}</button>
}

const hasValue = (r) => (r.values || []).some((v) => v !== null && Number(v) !== 0)

export function IrisPage({ page, onlyValues = false }) {
  if (!page) return null
  return (
    <div className="iris2-page">
      {page.blocks.map((b, bi) => {
        const rows = b.rows.filter((r) => !onlyValues || r.level === 0 || hasValue(r))
        return (
          <div className="iris2-block" key={bi}>
            <div className={`iris2-block-title ${bi === 0 ? 'first' : ''}`}>{b.title}</div>
            <div className="iris2-scroll"><table className="iris2-table">
              <thead>
                <tr><th className="desc">Description</th><th className="code">Code</th>{b.columns.map((c) => <th key={c} className="num">{c}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i} className={`lvl-${r.level} ${r.bold ? 'bold' : ''} ${r.code === '703000' ? (Number(r.amount) === 0 ? 'ok' : 'bad') : ''}`}>
                    <td className="desc">{r.label}{r.note && <div className="iris-note">{r.note}</div>}</td>
                    <td className="code">{r.code ? <span className="iris2-code">{r.code}</span> : ''}</td>
                    {b.columns.map((c, ci) => {
                      let v = (r.values || [])[ci]
                      if (v !== null && v !== undefined && Number(v) === 0 && r.level !== 0 && r.code !== '703000') v = null  // IRIS leaves empty lines blank
                      return <td key={c} className="num"><span className="iris2-cell">{v === null || v === undefined ? '' : rs(v)}</span><CopyBtn value={v} /></td>
                    })}
                  </tr>
                ))}
              </tbody>
            </table></div>
          </div>
        )
      })}
    </div>
  )
}

export function IrisMenu({ current, onSelect, marks = {} }) {
  return (
    <nav className="iris2-menu no-print">
      {IRIS_MENU.map((g) => {
        const open = g.pages.some(([id]) => id === current)
        return (
          <div key={g.group} className={`iris2-group ${open ? 'open' : ''}`}>
            <button type="button" className="iris2-group-head" onClick={() => onSelect(g.pages[0][0])}>{g.group}<span>›</span></button>
            {g.pages.map(([id, label]) => (
              <button type="button" key={id} className={`iris2-item ${id === current ? 'active' : ''}`} onClick={() => onSelect(id)}>
                – {label}{marks[id] && <span className="tab-dot" title="Needs attention">!</span>}
              </button>
            ))}
          </div>
        )
      })}
    </nav>
  )
}

export const PAGE_ORDER = IRIS_MENU.flatMap((g) => g.pages.map(([id]) => id))

export function pageTitle(id) {
  for (const g of IRIS_MENU) for (const [pid, label] of g.pages) if (pid === id) return [g.group, label]
  return ['', id]
}
