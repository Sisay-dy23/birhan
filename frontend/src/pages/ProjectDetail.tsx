import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, downloadFile } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Badge, Card, Empty, Field, ProgressBar, Spinner, Stat } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDate, fmtDateTime, fmtETB, titleCase } from '../lib/format'

export default function ProjectDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const role = user?.role || ''
  const canMonitor = ['admin', 'monitoring_officer'].includes(role)
  const canManage = ['admin', 'monitoring_officer', 'credit_officer'].includes(role)
  const [p, setP] = useState<any>(null)
  const [risk, setRisk] = useState<any>(null)
  const [error, setError] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false)
  const [report, setReport] = useState({ milestone_id: '', report_date: new Date().toISOString().slice(0, 10), progress_percent: '50', reported_spend: '', narrative: '', latitude: '9.03', longitude: '38.74', certification: false })
  const [upload, setUpload] = useState<{ reportId: number | null; file: File | null; doc_type: string; captured_at: string; latitude: string; longitude: string }>({ reportId: null, file: null, doc_type: 'photo', captured_at: new Date().toISOString().slice(0, 10), latitude: '9.03', longitude: '38.74' })
  const [expense, setExpense] = useState({ milestone_id: '', category: 'Materials & equipment', vendor: '', description: '', amount: '', expense_date: new Date().toISOString().slice(0, 10), payment_method: 'bank_transfer', invoice_number: '' })
  const [note, setNote] = useState('')

  const load = async () => {
    try {
      const [proj, r] = await Promise.all([api(`/projects/${id}`), api(`/projects/${id}/risk`)])
      setP(proj); setRisk(r)
      if (proj.milestones?.[0]) setReport((f) => ({ ...f, milestone_id: String(proj.milestones[0].id) }))
    } catch (e: any) { setError(e.message) }
  }
  useEffect(() => { load() }, [id])

  const run = async (fn: () => Promise<any>, success: string) => {
    setBusy(true); setError(''); setMsg('')
    try { await fn(); setMsg(success); await load() } catch (e: any) { setError(e.message) } finally { setBusy(false) }
  }

  const submitReport = (e: FormEvent) => {
    e.preventDefault()
    run(() => api(`/projects/${id}/reports`, { method: 'POST', body: JSON.stringify({ ...report, milestone_id: report.milestone_id ? Number(report.milestone_id) : null, progress_percent: Number(report.progress_percent), reported_spend: Number(report.reported_spend || 0), latitude: report.latitude ? Number(report.latitude) : null, longitude: report.longitude ? Number(report.longitude) : null }) }), 'Progress report submitted.')
  }

  const submitUpload = (e: FormEvent) => {
    e.preventDefault()
    if (!upload.reportId || !upload.file) return
    const fd = new FormData()
    fd.append('file', upload.file)
    fd.append('doc_type', upload.doc_type)
    if (upload.captured_at) fd.append('captured_at', upload.captured_at)
    if (upload.latitude) fd.append('latitude', upload.latitude)
    if (upload.longitude) fd.append('longitude', upload.longitude)
    run(() => api(`/projects/${id}/reports/${upload.reportId}/evidence`, { method: 'POST', body: fd }), 'Evidence uploaded and hashed.')
  }

  const submitExpense = (e: FormEvent) => {
    e.preventDefault()
    run(() => api(`/projects/${id}/expenses`, { method: 'POST', body: JSON.stringify({ ...expense, milestone_id: expense.milestone_id ? Number(expense.milestone_id) : null, amount: Number(expense.amount), invoice_number: expense.invoice_number || null }) }), 'Expense recorded and screened for anomalies.')
  }

  if (error && !p) return <AlertBox>{error}</AlertBox>
  if (!p) return <Spinner />

  const progress = p.progress || risk?.progress || {}
  const eligibleReports = p.reports || []

  return (
    <div className="space-y-5">
      <PageHeader
        title={p.title}
        subtitle={`${p.sme_name} · ${p.sector} · ${p.region} · ${fmtDate(p.start_date)} → ${fmtDate(p.end_date)}`}
        actions={<><Badge value={p.status} /><Link to="/app/projects" className="btn-secondary">← Projects</Link></>}
      />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Approved budget" value={fmtETB(p.approved_budget, true)} hint={`Disbursed ${fmtETB(p.disbursed_amount, true)}`} />
        <Stat label="Actual progress" value={`${progress.actual_progress ?? 0}%`} hint={`Expected ${progress.expected_progress ?? 0}% by time elapsed`} tone={(progress.actual_progress ?? 0) + 10 < (progress.expected_progress ?? 0) ? 'bad' : 'good'} />
        <Stat label="Spend vs budget" value={fmtETB(progress.spent ?? 0, true)} hint={`${progress.spend_pct ?? 0}% of approved ${fmtETB(progress.budget ?? p.approved_budget, true)}`} />
        <Stat label="Delay risk (model)" value={`${Math.round((p.delay_risk || 0) * 100)}%`} hint={`${titleCase(p.risk_level)} risk · ${risk?.model_version || 'model'}`} tone={p.risk_level === 'high' ? 'bad' : p.risk_level === 'medium' ? 'warn' : 'good'} />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card title="Early-warning risk factors" subtitle="Deterministic checks shown alongside the delay-risk model" className="lg:col-span-2">
          {p.risk_factors?.length ? (
            <ul className="space-y-2">
              {p.risk_factors.map((f: any, i: number) => (
                <li key={i} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 p-2.5 text-sm">
                  <div><p className="font-semibold text-slate-800">{f.label}</p><p className="text-xs text-slate-500">{f.value}</p></div>
                  <Badge value={f.status === 'ok' ? '' : f.status === 'alert' ? 'high' : 'medium'}>{titleCase(f.status || 'info')}</Badge>
                </li>
              ))}
            </ul>
          ) : <Empty title="No risk factors computed" />}
          {risk?.model_metrics && <p className="mt-3 text-xs text-slate-500">Delay model {risk.model_version}: synthetic training ROC-AUC {risk.model_metrics.roc_auc ?? '—'} · PR-AUC {risk.model_metrics.pr_auc ?? '—'}. Used for prioritisation, not automatic action.</p>}
        </Card>
        <Card title="Progress" subtitle="Milestone-weighted actual vs time-elapsed expected">
          <div className="space-y-3">
            <div><div className="mb-1 flex justify-between text-sm"><span>Actual</span><span className="font-semibold">{progress.actual_progress ?? 0}%</span></div><ProgressBar value={progress.actual_progress ?? 0} /></div>
            <div><div className="mb-1 flex justify-between text-sm"><span>Expected</span><span className="font-semibold">{progress.expected_progress ?? 0}%</span></div><ProgressBar value={progress.expected_progress ?? 0} tone="bg-slate-400" /></div>
            <div><div className="mb-1 flex justify-between text-sm"><span>Budget utilised</span><span className="font-semibold">{progress.spend_pct ?? 0}%</span></div><ProgressBar value={progress.spend_pct ?? 0} tone="bg-amber-500" /></div>
            <p className="pt-1 text-xs text-slate-500">Disbursed {fmtETB(p.disbursed_amount, true)} ({Math.round((p.disbursed_amount / Math.max(p.approved_budget, 1)) * 100)}% of approved budget)</p>
          </div>
        </Card>
      </div>

      <Card title="Milestones" subtitle="Borrower progress reports update milestone completion; monitoring officers verify evidence.">
        <div className="overflow-auto">
          <table className="w-full min-w-[760px] text-sm">
            <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">#</th><th className="pb-2">Milestone</th><th className="pb-2">Planned</th><th className="pb-2 text-right">Budget</th><th className="pb-2 text-right">Spend</th><th className="pb-2 text-right">Progress</th><th className="pb-2">Status</th><th className="pb-2">Verification</th><th /></tr></thead>
            <tbody>
              {p.milestones.map((m: any) => (
                <tr key={m.id} className="border-t border-slate-100 align-top">
                  <td className="py-2.5">{m.seq}</td>
                  <td className="py-2.5"><p className="font-medium text-slate-800">{m.title}</p><p className="text-xs text-slate-400">{m.description}</p></td>
                  <td className="py-2.5 text-xs text-slate-500">{fmtDate(m.planned_start)}<br />→ {fmtDate(m.planned_end)}</td>
                  <td className="py-2.5 text-right">{fmtETB(m.planned_budget, true)}</td>
                  <td className="py-2.5 text-right">{fmtETB(m.actual_spend, true)}</td>
                  <td className="py-2.5 text-right font-semibold">{m.progress_percent}%</td>
                  <td className="py-2.5"><Badge value={m.status === 'completed' ? 'completed' : m.status === 'in_progress' ? 'under_review' : m.status === 'overdue' ? 'overdue' : ''}>{titleCase(m.status)}</Badge></td>
                  <td className="py-2.5"><Badge value={m.verification_status === 'verified' ? 'verified' : m.verification_status === 'returned' ? 'flagged' : m.verification_status === 'unverified' ? 'pending' : m.verification_status}>{titleCase(m.verification_status)}</Badge></td>
                  <td className="py-2.5 text-right">
                    {canMonitor && m.progress_percent >= 100 && m.verification_status !== 'verified' && (
                      <button className="text-xs font-semibold text-birhan-700 hover:underline" disabled={busy} onClick={() => run(() => api(`/projects/${p.id}/milestones/${m.id}/verify`, { method: 'PATCH', body: JSON.stringify({ decision: 'verified', note: 'Verified against submitted evidence.' }) }), 'Milestone verified.')}>Verify</button>
                    )}
                    {canMonitor && m.verification_status === 'verified' && <button className="text-xs font-semibold text-rose-600 hover:underline" disabled={busy} onClick={() => { const n = window.prompt('What needs to be corrected?'); if (n) run(() => api(`/projects/${p.id}/milestones/${m.id}/verify`, { method: 'PATCH', body: JSON.stringify({ decision: 'returned', note: n }) }), 'Milestone returned.') }}>Return</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Progress reports & evidence" subtitle="Every upload is SHA-256 hashed; duplicates, missing GPS and date inconsistencies are flagged automatically.">
          {eligibleReports.length ? (
            <ul className="space-y-3">
              {[...eligibleReports].reverse().map((r: any) => (
                <li key={r.id} className="rounded-xl border border-slate-200 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-slate-800">{fmtDate(r.report_date)} · {r.progress_percent}% · spend {fmtETB(r.reported_spend, true)}</span>
                    <Badge value={r.status === 'accepted' ? 'approved' : r.status === 'returned' ? 'flagged' : r.status} />
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{r.narrative}</p>
                  {r.latitude && <p className="mt-1 text-[11px] text-slate-400">GPS {r.latitude.toFixed(3)}, {r.longitude?.toFixed(3)}</p>}
                  {r.evidence?.length > 0 && (
                    <ul className="mt-2 space-y-1.5">
                      {r.evidence.map((ev: any) => (
                        <li key={ev.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-2 py-1.5 text-xs">
                          <button onClick={() => downloadFile(`/evidence/${ev.id}/file`, ev.original_name)} className="font-medium text-birhan-700 hover:underline">{titleCase(ev.doc_type)}: {ev.original_name}</button>
                          <span className="flex items-center gap-2">
                            <Badge value={ev.verification_status === 'verified' ? 'verified' : ev.verification_status === 'flagged' ? 'flagged' : 'pending'} />
                            {canMonitor && ev.verification_status !== 'verified' && <button className="font-semibold text-birhan-700 hover:underline" onClick={() => run(() => api(`/evidence/${ev.id}/verify`, { method: 'PATCH', body: JSON.stringify({ decision: 'verified', notes: 'Checked by monitoring officer.' }) }), 'Evidence verified.')}>Verify</button>}
                            {canMonitor && ev.verification_status !== 'flagged' && <button className="font-semibold text-rose-600 hover:underline" onClick={() => { const n = window.prompt('Reason for flagging?'); if (n) run(() => api(`/evidence/${ev.id}/verify`, { method: 'PATCH', body: JSON.stringify({ decision: 'flagged', notes: n }) }), 'Evidence flagged.') }}>Flag</button>}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                  <button className="mt-2 text-xs font-semibold text-birhan-700 hover:underline" onClick={() => setUpload({ ...upload, reportId: r.id })}>Attach evidence to this report</button>
                  {upload.reportId === r.id && (
                    <form onSubmit={submitUpload} className="mt-2 grid gap-2 rounded-lg border border-birhan-200 bg-birhan-50 p-3 sm:grid-cols-2">
                      <Field label="File (JPG, PNG, WebP, PDF, TXT ≤ 8 MB)"><input className="input" type="file" accept="image/*,.pdf,.txt" onChange={(e) => setUpload({ ...upload, file: e.target.files?.[0] || null })} required /></Field>
                      <Field label="Document type">
                        <select className="input" value={upload.doc_type} onChange={(e) => setUpload({ ...upload, doc_type: e.target.value })}>
                          {['photo', 'receipt', 'invoice', 'contract', 'bank_statement', 'inspection', 'other'].map((d) => <option key={d} value={d}>{titleCase(d)}</option>)}
                        </select>
                      </Field>
                      <Field label="Captured date"><input className="input" type="date" value={upload.captured_at} onChange={(e) => setUpload({ ...upload, captured_at: e.target.value })} /></Field>
                      <div className="grid grid-cols-2 gap-2">
                        <Field label="Latitude"><input className="input" value={upload.latitude} onChange={(e) => setUpload({ ...upload, latitude: e.target.value })} /></Field>
                        <Field label="Longitude"><input className="input" value={upload.longitude} onChange={(e) => setUpload({ ...upload, longitude: e.target.value })} /></Field>
                      </div>
                      <div className="sm:col-span-2"><button className="btn-primary" disabled={busy || !upload.file}>Upload evidence</button></div>
                    </form>
                  )}
                </li>
              ))}
            </ul>
          ) : <Empty title="No progress reports yet" />}

          {p.status !== 'completed' && p.status !== 'cancelled' && (
            <form onSubmit={submitReport} className="mt-4 space-y-3 rounded-xl bg-slate-50 p-4">
              <h4 className="text-sm font-semibold text-slate-800">Submit a progress report</h4>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Milestone">
                  <select className="input" value={report.milestone_id} onChange={(e) => setReport({ ...report, milestone_id: e.target.value })}>
                    {p.milestones.map((m: any) => <option key={m.id} value={m.id}>{m.title} ({m.progress_percent}%)</option>)}
                  </select>
                </Field>
                <Field label="Report date"><input className="input" type="date" value={report.report_date} onChange={(e) => setReport({ ...report, report_date: e.target.value })} required /></Field>
                <Field label="Progress (%)"><input className="input" type="number" min={0} max={100} value={report.progress_percent} onChange={(e) => setReport({ ...report, progress_percent: e.target.value })} required /></Field>
                <Field label="Spend reported (ETB)"><input className="input" type="number" min={0} value={report.reported_spend} onChange={(e) => setReport({ ...report, reported_spend: e.target.value })} /></Field>
              </div>
              <Field label="Narrative (min 10 characters)"><textarea className="input" rows={3} minLength={10} value={report.narrative} onChange={(e) => setReport({ ...report, narrative: e.target.value })} required placeholder="What was completed, by whom, and any issues?" /></Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Latitude"><input className="input" value={report.latitude} onChange={(e) => setReport({ ...report, latitude: e.target.value })} /></Field>
                <Field label="Longitude"><input className="input" value={report.longitude} onChange={(e) => setReport({ ...report, longitude: e.target.value })} /></Field>
              </div>
              <label className="flex items-start gap-2 text-sm text-slate-600"><input type="checkbox" checked={report.certification} onChange={(e) => setReport({ ...report, certification: e.target.checked })} required className="mt-1" /> I certify this report is accurate and complete.</label>
              <button className="btn-primary" disabled={busy}>Submit report</button>
            </form>
          )}
        </Card>

        <div className="space-y-5">
          <Card title="Expenses & anomaly screening" subtitle="Rule checks (duplicate invoice, over-budget, category outliers) plus an unsupervised anomaly score.">
            {p.expenses?.length ? (
              <div className="max-h-64 overflow-auto">
                <table className="w-full text-sm">
                  <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Date</th><th className="pb-2">Vendor / category</th><th className="pb-2 text-right">Amount</th><th className="pb-2">Flag</th></tr></thead>
                  <tbody>
                    {[...p.expenses].reverse().map((ex: any) => (
                      <tr key={ex.id} className="border-t border-slate-100">
                        <td className="py-2 text-xs text-slate-500">{fmtDate(ex.expense_date)}</td>
                        <td className="py-2"><p className="font-medium text-slate-700">{ex.vendor}</p><p className="text-xs text-slate-400">{ex.category}{ex.invoice_number ? ` · ${ex.invoice_number}` : ''}</p></td>
                        <td className="py-2 text-right">{fmtETB(ex.amount, true)}</td>
                        <td className="py-2">{ex.anomaly_flags?.length ? <Badge value="high">{ex.anomaly_flags.length} flag(s)</Badge> : <Badge value="">Clean</Badge>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Empty title="No expenses recorded" />}
            {p.expenses?.some((e: any) => e.anomaly_flags?.length) && (
              <div className="mt-3 space-y-1 text-xs text-rose-700">
                {p.expenses.filter((e: any) => e.anomaly_flags?.length).slice(-3).map((e: any) => (
                  <p key={e.id}><strong>{fmtETB(e.amount)} {e.vendor}:</strong> {e.anomaly_flags.map((f: any) => f.message).join(' ')}</p>
                ))}
              </div>
            )}
            {p.status !== 'completed' && p.status !== 'cancelled' && (
              <form onSubmit={submitExpense} className="mt-4 space-y-3 rounded-xl bg-slate-50 p-4">
                <h4 className="text-sm font-semibold text-slate-800">Record an expense</h4>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Milestone">
                    <select className="input" value={expense.milestone_id} onChange={(e) => setExpense({ ...expense, milestone_id: e.target.value })}>
                      <option value="">— None —</option>
                      {p.milestones.map((m: any) => <option key={m.id} value={m.id}>{m.title}</option>)}
                    </select>
                  </Field>
                  <Field label="Category"><input className="input" value={expense.category} onChange={(e) => setExpense({ ...expense, category: e.target.value })} required /></Field>
                  <Field label="Vendor"><input className="input" value={expense.vendor} onChange={(e) => setExpense({ ...expense, vendor: e.target.value })} required /></Field>
                  <Field label="Amount (ETB)"><input className="input" type="number" min={1} value={expense.amount} onChange={(e) => setExpense({ ...expense, amount: e.target.value })} required /></Field>
                  <Field label="Date"><input className="input" type="date" value={expense.expense_date} onChange={(e) => setExpense({ ...expense, expense_date: e.target.value })} required /></Field>
                  <Field label="Payment method">
                    <select className="input" value={expense.payment_method} onChange={(e) => setExpense({ ...expense, payment_method: e.target.value })}>
                      <option value="bank_transfer">Bank transfer</option><option value="cheque">Cheque</option><option value="mobile_money">Mobile money</option><option value="cash">Cash</option>
                    </select>
                  </Field>
                  <Field label="Invoice number"><input className="input" value={expense.invoice_number} onChange={(e) => setExpense({ ...expense, invoice_number: e.target.value })} /></Field>
                  <Field label="Description"><input className="input" value={expense.description} onChange={(e) => setExpense({ ...expense, description: e.target.value })} /></Field>
                </div>
                <button className="btn-primary" disabled={busy}>Record expense</button>
              </form>
            )}
          </Card>

          <Card title="Repayment schedule" subtitle="Instalments are generated from the approved budget, tenor and indicative rate.">
            {p.repayments?.length ? (
              <div className="max-h-64 overflow-auto">
                <table className="w-full text-sm">
                  <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Due</th><th className="pb-2 text-right">Due</th><th className="pb-2 text-right">Paid</th><th className="pb-2">Status</th><th /></tr></thead>
                  <tbody>
                    {p.repayments.map((r: any) => (
                      <tr key={r.id} className="border-t border-slate-100">
                        <td className="py-2 text-xs">{fmtDate(r.due_date)}</td>
                        <td className="py-2 text-right">{fmtETB(r.amount_due, true)}</td>
                        <td className="py-2 text-right">{fmtETB(r.amount_paid, true)}</td>
                        <td className="py-2"><Badge value={r.status} /></td>
                        <td className="py-2 text-right">{canManage && r.status !== 'paid' && <button className="text-xs font-semibold text-birhan-700 hover:underline" disabled={busy} onClick={() => run(() => api(`/projects/${p.id}/repayments/${r.id}`, { method: 'PATCH', body: JSON.stringify({ amount_paid: r.amount_due, paid_date: new Date().toISOString().slice(0, 10) }) }), 'Repayment recorded.')}>Mark paid</button>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Empty title="No repayment schedule" />}
          </Card>

          {canManage && (
            <Card title="Project status" subtitle="Officers can update the delivery status.">
              <div className="flex flex-wrap items-end gap-2">
                <div className="flex-1"><Field label="Status"><select className="input" value={p.status} onChange={(e) => setP({ ...p, status: e.target.value })}>{['active', 'at_risk', 'completed', 'cancelled', 'planned'].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</select></Field></div>
                <button className="btn-primary" disabled={busy} onClick={() => run(() => api(`/projects/${p.id}/status`, { method: 'PATCH', body: JSON.stringify({ status: p.status }) }), 'Project status updated.')}>Update status</button>
              </div>
            </Card>
          )}
        </div>
      </div>

      <Card title="Project alerts" subtitle="Early-warning notifications linked to this project">
        {p.alerts?.length ? (
          <ul className="space-y-2">
            {p.alerts.map((a: any) => (
              <li key={a.id} className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-slate-200 p-3">
                <div><p className="text-sm font-semibold text-slate-800">{a.title}</p><p className="text-xs text-slate-500">{a.message} · {fmtDateTime(a.created_at)}</p></div>
                <div className="flex items-center gap-2"><Badge value={a.severity} /><Badge value={a.status} /></div>
              </li>
            ))}
          </ul>
        ) : <Empty title="No alerts on this project" />}
        <Link to="/app/alerts" className="mt-3 inline-block text-sm font-semibold text-birhan-700">Manage all alerts →</Link>
      </Card>
    </div>
  )
}
