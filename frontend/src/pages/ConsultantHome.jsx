import { Link } from 'react-router-dom'
import { useAuth } from '../auth'
import { Alert, Panel } from '../components/ui'

export default function ConsultantHome() {
  const { me } = useAuth()
  const status = me.consultant_profile?.verification_status
  return (
    <>
      <div className="page-title"><h1>Consultant Home</h1><span className="crumb">Home</span></div>
      {status === 'VERIFIED' && <Alert type="success">Your consultant account is <b>verified</b>.</Alert>}
      {status === 'PENDING' && <Alert type="info">Your account is <b>waiting for verification</b> by an administrator. Please complete your <Link to="/profile">professional information</Link>.</Alert>}
      {status === 'REJECTED' && <Alert type="error">Your verification was not approved. Update your <Link to="/profile">professional information</Link> and contact support.</Alert>}
      <Panel title="Client cases">
        <p className="empty">When taxpayers share their tax year with you, their cases will appear here. Case review, comments and decisions are part of the next release.</p>
      </Panel>
    </>
  )
}
