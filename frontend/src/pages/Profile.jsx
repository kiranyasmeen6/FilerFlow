import { useState } from 'react'
import { api, fmtDate } from '../api'
import { useAuth } from '../auth'
import { Alert, FormRow, Panel } from '../components/ui'

function PasswordForm() {
  const [f, setF] = useState({ current_password: '', new_password: '', confirm: '' })
  const [msg, setMsg] = useState(['', ''])
  const submit = async (e) => {
    e.preventDefault()
    if (f.new_password !== f.confirm) return setMsg(['error', 'The new passwords do not match.'])
    try {
      await api('/auth/change-password', { method: 'POST', body: { current_password: f.current_password, new_password: f.new_password } })
      setMsg(['success', 'Password changed.']); setF({ current_password: '', new_password: '', confirm: '' })
    } catch (err) { setMsg(['error', err.message]) }
  }
  return (
    <Panel title="Change password">
      <form onSubmit={submit} className="form-grid">
        <Alert type={msg[0]}>{msg[1]}</Alert>
        <FormRow label="Current password" required><input type="password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} required autoComplete="current-password" /></FormRow>
        <FormRow label="New password" required hint="At least 8 characters, with letters and numbers."><input type="password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} required minLength={8} autoComplete="new-password" /></FormRow>
        <FormRow label="Type new password again" required><input type="password" value={f.confirm} onChange={(e) => setF({ ...f, confirm: e.target.value })} required autoComplete="new-password" /></FormRow>
        <div className="form-actions"><button className="btn btn-primary">Change password</button></div>
      </form>
    </Panel>
  )
}

export default function Profile() {
  const { me, setMe } = useAuth()
  const isTaxpayer = me.user.role === 'TAXPAYER'
  const isConsultant = me.user.role === 'CONSULTANT'
  const p = me.taxpayer_profile || {}
  const c = me.consultant_profile || {}
  const [form, setForm] = useState({
    full_name: me.user.full_name,
    taxpayer_identification_number: p.taxpayer_identification_number || '',
    taxpayer_category: p.taxpayer_category || '',
    contact_information: p.contact_information || '',
    address: p.address || '',
    professional_information: c.professional_information || '',
  })
  const [msg, setMsg] = useState(['', ''])
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const save = async (e) => {
    e.preventDefault()
    try {
      let res
      if (isTaxpayer) {
        const { professional_information, ...body } = form
        res = await api('/me/taxpayer-profile', { method: 'PUT', body })
      } else if (isConsultant) {
        res = await api('/me/consultant-profile', { method: 'PUT', body: { full_name: form.full_name, professional_information: form.professional_information } })
      }
      setMe(res); setMsg(['success', 'Your profile has been saved.'])
    } catch (err) { setMsg(['error', err.message]) }
  }

  return (
    <>
      <div className="page-title"><h1>My Profile</h1><span className="crumb">Home › Profile</span></div>
      <Panel title="Account information">
        <form onSubmit={save} className="form-grid">
          <Alert type={msg[0]} onClose={() => setMsg(['', ''])}>{msg[1]}</Alert>
          <FormRow label="Full name" required><input value={form.full_name} onChange={set('full_name')} required disabled={!isTaxpayer && !isConsultant} /></FormRow>
          <FormRow label="Email"><input value={me.user.email} disabled /></FormRow>
          <FormRow label="Username" hint="You can log in with your email or this username."><input value={me.user.username} disabled /></FormRow>
          <FormRow label="Member since"><input value={fmtDate(me.user.created_at)} disabled /></FormRow>
          {isTaxpayer && (<>
            <FormRow label="CNIC or NTN" hint="CNIC: 13 digits (35202-1234567-1). NTN: 7 digits (1234567-8).">
              <input value={form.taxpayer_identification_number} onChange={set('taxpayer_identification_number')} placeholder="35202-1234567-1" />
            </FormRow>
            <FormRow label="Taxpayer category" hint="Salaried = you receive a salary. Business = you run a business or freelance.">
              <select value={form.taxpayer_category} onChange={set('taxpayer_category')}>
                <option value="">-- Select --</option>
                {me.taxpayer_categories.map((x) => <option key={x}>{x}</option>)}
              </select>
            </FormRow>
            <FormRow label="Mobile number"><input value={form.contact_information} onChange={set('contact_information')} placeholder="0300-1234567" inputMode="tel" /></FormRow>
            <FormRow label="Address"><textarea rows={2} value={form.address} onChange={set('address')} /></FormRow>
          </>)}
          {isConsultant && (
            <FormRow label="Professional information" hint="Short internal note. Your qualifications, licence numbers and certificates go on the My Verification page.">
              <textarea rows={4} value={form.professional_information} onChange={set('professional_information')} />
            </FormRow>
          )}
          {(isTaxpayer || isConsultant) && <div className="form-actions"><button className="btn btn-primary">Save profile</button></div>}
        </form>
      </Panel>
      <PasswordForm />
    </>
  )
}
