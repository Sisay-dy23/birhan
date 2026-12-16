import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Badge, Card, Empty, Icon, Spinner, Tabs } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDateTime, titleCase } from '../lib/format'

export default function Alerts() {
  const { user } = useAuth()
  const isStaff = user?.role !== 'sme'
  const [alerts, setAlerts] = useState<any[] | null>(null)
  const [tab, setTab] = useState('open')
  const [error, setError] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false)
  const [noteFor, setNoteFor] = useState<number | null>(null)
  const [actionKind, setActionKind] = useState<'resolve' | 'dismiss'>('resolve')
  const [note, setNote] = useState('')

  const load = () => api('/alerts').then(setAlerts).catch((e) => setError(e.message))
  useEffect(() => { load() }, [])

  const act = async (id: number, action: string, text?: string) => {
    setBusy(true); setError(''); setMsg('')
    try {
      await api(`/alerts/${id}`, { method: 'PATCH', body: JSON.stringify({ action, note: text }) })
      setMsg(action === 'acknowledge' ? 'Alert acknowledged. Your monitoring officer can see you are acting on it.' : action === 'resolve' ? 'Alert resolved with your explanation.' : 'Alert dismissed with your explanation.')
      setNoteFor(null); setNote('')
      await load()
    } catch (e: any) { setError(e.message) } finally { setBusy(false) }
  }

  if (!alerts) return <Spinner />
  const counts = { open: alerts.filter((a) => a.status === 'open').length, acknowledged: alerts.filter((a) => a.status === 'acknowledged').length, resolved: alerts.filter((a) => a.status === 'resolved').length, dismissed: alerts.filter((a) => a.status === 'dismissed').length }
  const filtered = alerts.filter((a) => a.status === tab)

  return (
    <div className="space-y-4">
      <PageHeader
        title="Early-warning alerts"
        subtitle={isStaff ? 'Prioritised alerts for overdue milestones, expenditure anomalies, evidence problems, repayment issues and project delay risk. Flags indicate items for human investigation — never confirmed fraud.' : 'Alerts raised on your projects. Acknowledge an alert to let your monitoring officer know you are acting on it.'}
      />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}
      <Tabs tabs={[{ id: 'open', label: 'Open', count: counts.open }, { id: 'acknowledged', label: 'Acknowledged', count: counts.acknowledged }, { id: 'resolved', label: 'Resolved', count: counts.resolved }, { id: 'dismissed', label: 'Dismissed', count: counts.dismissed }]} active={tab} onChange={setTab} />
      {filtered.length ? (
        <div className="space-y-3">
          {filtered.map((a) => (
            <Card key={a.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold text-birhan-900">{a.title}</span>
                    <Badge value={a.severity} />
                    <Badge value="">{titleCase(a.alert_type)}</Badge>
                  </div>
                  <p className="mt-1 text-sm text-slate-600">{a.what_detected || a.message}</p>
                  <p className="mt-1 text-xs text-slate-400">
                    {a.project_title && a.project_id ? <Link to={`/app/projects/${a.project_id}`} className="link">{a.project_title}</Link> : a.project_title}
                    {a.sme_name ? ` · ${a.sme_name}` : ''} · {fmtDateTime(a.created_at)}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {a.status === 'open' && <button className="btn-secondary" disabled={busy} onClick={() => act(a.id, 'acknowledge')}>Acknowledge</button>}
                  {isStaff && ['open', 'acknowledged'].includes(a.status) && (
                    <>
                      <button className="btn-primary" disabled={busy} onClick={() => { setNoteFor(a.id); setActionKind('resolve'); setNote('') }}>Resolve…</button>
                      <button className="btn-secondary" disabled={busy} onClick={() => { setNoteFor(a.id); setActionKind('dismiss'); setNote('') }}>Dismiss…</button>
                    </>
                  )}
                </div>
              </div>

              <div className="mt-3 grid gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-sm md:grid-cols-2">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Why it was flagged</p>
                  <p className="mt-0.5 text-slate-700">{a.why_flagged || 'An automated monitoring rule or model flagged this item for review.'}</p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Supporting evidence</p>
                  {a.supporting_evidence?.length ? (
                    <ul className="mt-0.5 space-y-0.5 text-slate-700">{a.supporting_evidence.map((e: string, i: number) => <li key={i} className="flex gap-1.5"><span className="text-slate-400">•</span>{e}</li>)}</ul>
                  ) : <p className="mt-0.5 text-slate-500">See alert details and linked project records.</p>}
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Potential impact</p>
                  <p className="mt-0.5 text-slate-700">{a.potential_impact || 'If unaddressed, this may affect project delivery or repayment capacity.'}</p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Recommended human investigation</p>
                  <p className="mt-0.5 text-slate-700">{a.recommended_action || 'Contact the borrower or monitoring officer to confirm the facts before acting.'}</p>
                </div>
              </div>

              {a.not_confirmed_fraud && (
                <p className="mt-2 flex items-center gap-1.5 text-xs text-slate-500"><Icon name="info" className="h-3.5 w-3.5" /> Unusual activity is not treated as confirmed fraud. A person must investigate before any action is taken.</p>
              )}

              {noteFor === a.id && (
                <form
                  className="mt-3 space-y-2 rounded-xl border border-birhan-200 bg-birhan-50 p-3"
                  onSubmit={(e) => { e.preventDefault(); if (note.trim().length < 3) return; act(a.id, actionKind, note) }}
                >
                  <label className="block">
                    <span className="label">{actionKind === 'resolve' ? 'Resolution note (what was found / done?)' : 'Reason for dismissing (required)'}</span>
                    <textarea className="input" rows={2} value={note} onChange={(e) => setNote(e.target.value)} required minLength={3} placeholder={actionKind === 'resolve' ? 'e.g. Borrower explained the invoice was split across two payments; receipts verified.' : 'e.g. Duplicate expense entry, not a separate transaction.'} />
                  </label>
                  <div className="flex gap-2">
                    <button className="btn-primary" disabled={busy}>{actionKind === 'resolve' ? 'Save resolution' : 'Dismiss alert'}</button>
                    <button type="button" className="btn-secondary" onClick={() => setNoteFor(null)}>Cancel</button>
                  </div>
                </form>
              )}

              {a.resolution_note && (
                <p className="mt-2 rounded-lg bg-slate-50 p-2 text-xs text-slate-600">
                  <strong>{a.status === 'dismissed' ? 'Dismissal note' : 'Resolution note'}:</strong> {a.resolution_note}
                  {a.resolved_at ? ` · ${fmtDateTime(a.resolved_at)}` : ''}
                </p>
              )}
            </Card>
          ))}
        </div>
      ) : <Card><Empty title={`No ${tab} alerts`} hint={tab === 'open' ? 'Nothing needs attention right now.' : undefined} /></Card>}
    </div>
  )
}
