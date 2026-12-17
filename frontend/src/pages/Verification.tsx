import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, downloadFile } from '../lib/api'
import { AlertBox, Badge, Card, Empty, Field, Spinner, Stat, Tabs } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDate, fmtDateTime, fmtETB, titleCase } from '../lib/format'

const VERIF_CLASS: Record<string, string> = {
  verified: 'border-teal-200 bg-teal-50 text-teal-800',
  document_supported: 'border-birhan-200 bg-birhan-50 text-birhan-800',
  self_reported: 'border-gold-200 bg-gold-50 text-gold-800',
  needs_review: 'border-amber-200 bg-amber-50 text-amber-800',
}
const STATUS_OPTIONS = [
  { value: 'document_supported', label: 'Document-supported (reviewed, not independently confirmed)' },
  { value: 'self_reported', label: 'Self-reported (no reviewed support yet)' },
  { value: 'needs_review', label: 'Needs review (discrepancy / missing item)' },
  { value: 'verified', label: 'Verified (authorised source confirmation required)' },
]

function StatusBadge({ status, label }: { status: string; label?: string }) {
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full border px-2 py-0.5 text-[11px] font-semibold ${VERIF_CLASS[status] || 'border-slate-200 bg-slate-100 text-slate-600'}`}>
      {label || titleCase(status)}
    </span>
  )
}

export default function Verification() {
  const { id } = useParams()
  const [smes, setSmes] = useState<any[]>([])
  const [smeId, setSmeId] = useState<number | null>(id ? Number(id) : null)
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [tab, setTab] = useState('records')
  const [decision, setDecision] = useState<{ kind: 'record' | 'doc'; id: number; label: string } | null>(null)
  const [decForm, setDecForm] = useState({ status: 'document_supported', note: '', authorized_source: '', authorized_ref: '' })
  const [reqForm, setReqForm] = useState({ category: 'bank_statement', period: '', message: '' })

  useEffect(() => {
    api<any[]>('/smes').then((list) => {
      setSmes(list)
      if (!id && list.length && smeId === null) setSmeId(list[0].id)
    }).catch((e) => { setError(e.message); setLoading(false) })
  }, [])

  const load = async (target: number) => {
    setLoading(true); setError(''); setMsg(''); setDecision(null)
    try {
      const d = await api(`/smes/${target}/verification`)
      setData(d)
    } catch (e: any) { setError(e.message); setData(null) } finally { setLoading(false) }
  }

  useEffect(() => { if (smeId) load(smeId) }, [smeId])

  const selectedSme = useMemo(() => smes.find((s) => s.id === smeId), [smes, smeId])

  const refresh = async () => { if (smeId) await load(smeId) }

  const openDecision = (kind: 'record' | 'doc', id: number, label: string, current?: string) => {
    setDecision({ kind, id, label })
    setDecForm({ status: current && current !== 'verified' ? current : 'document_supported', note: '', authorized_source: '', authorized_ref: '' })
    setMsg(''); setError('')
  }

  const submitDecision = async (e: FormEvent) => {
    e.preventDefault(); setError(''); setMsg('')
    if (!smeId || !decision) return
    try {
      const body = {
        verification_status: decForm.status,
        decision: decForm.status,
        note: decForm.note || null,
        authorized_source: decForm.status === 'verified' ? decForm.authorized_source : null,
        authorized_ref: decForm.status === 'verified' ? decForm.authorized_ref : null,
      }
      if (decision.kind === 'record') {
        await api(`/smes/${smeId}/financials/${decision.id}/verify`, { method: 'POST', body: JSON.stringify(body) })
      } else {
        await api(`/smes/${smeId}/documents/${decision.id}/review`, { method: 'POST', body: JSON.stringify(body) })
      }
      setMsg(`Decision recorded: ${titleCase(decForm.status)}. The reason is stored for audit.`)
      setDecision(null)
      await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const requestDoc = async (e: FormEvent) => {
    e.preventDefault(); setError(''); setMsg('')
    if (!smeId) return
    try {
      await api(`/smes/${smeId}/document-requests`, {
        method: 'POST',
        body: JSON.stringify({ category: reqForm.category, period: reqForm.period || null, message: reqForm.message }),
      })
      setMsg('Document request sent to the business.')
      setReqForm({ category: reqForm.category, period: '', message: '' })
      await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const cancelRequest = async (reqId: number) => {
    if (!smeId) return
    try {
      await api(`/smes/${smeId}/document-requests/${reqId}/cancel`, { method: 'POST' })
      setMsg('Request cancelled.'); await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const downloadDoc = async (doc: any) => {
    if (!smeId) return
    try { await downloadFile(`/smes/${smeId}/documents/${doc.id}/download`, doc.original_name || 'document') } catch (e: any) { setError(e.message) }
  }

  const counts = data?.statuses
  const checks: any[] = data?.checks || []

  return (
    <div className="space-y-5">
      <PageHeader
        title="Verification workspace"
        subtitle="Compare declared figures against supporting evidence, distinguish verified from unverified information, request additional documents, and record reasoned verification decisions. Final credit decisions remain a human decision in Credit assessment."
        actions={<Link to="/app/credit" className="btn-secondary text-xs">Open Credit assessment →</Link>}
      />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}

      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[260px] flex-1">
            <Field label="Business" hint="Only businesses permitted for your role appear here. Financing partners see only businesses that shared with their institution.">
              <select className="input" value={smeId ?? ''} onChange={(e) => { setSmeId(Number(e.target.value)); if (selectedSme) setDecision(null) }}>
                <option value="">Select a business…</option>
                {smes.map((s) => <option key={s.id} value={s.id}>{s.business_name} — {s.city}</option>)}
              </select>
            </Field>
          </div>
          {smeId && <Link to={`/app/smes/${smeId}`} className="btn-secondary text-xs">Open business profile</Link>}
          {smeId && <button className="btn-secondary text-xs" onClick={refresh}>Refresh</button>}
        </div>
      </Card>

      {!smeId && <Empty title="Select a business to begin verification" />}
      {smeId && loading && <Spinner />}
      {smeId && !loading && data && (
        <>
          <AlertBox kind="info">{data.integration_note}</AlertBox>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <Stat icon="check" label="Verified" value={counts.verified} hint="Authorised-source confirmation" tone="good" />
            <Stat icon="reports" label="Document-supported" value={counts.document_supported} hint="Reviewed, not independently confirmed" />
            <Stat icon="info" label="Self-reported" value={counts.self_reported} hint="No reviewed support yet" />
            <Stat icon="warn" label="Needs review" value={counts.needs_review} hint={`${counts.records_total} record(s) total`} tone={counts.needs_review ? 'warn' : 'default'} />
            <Stat icon="lock" label="Documents" value={counts.documents_total} hint={`${counts.documents_awaiting_review} awaiting review · ${counts.open_document_requests} open request(s)`} />
          </div>
          <AlertBox kind="warning">{data.disclaimer}</AlertBox>

          <Tabs
            active={tab}
            onChange={setTab}
            tabs={[
              { id: 'records', label: 'Reported figures vs evidence', count: data.records.length },
              { id: 'documents', label: 'Uploaded documents', count: data.documents.length },
              { id: 'checks', label: 'Consistency checks', count: checks.length },
              { id: 'requests', label: 'Document requests', count: data.open_requests.length },
            ]}
          />

          {decision && (
            <Card title={`Record verification decision — ${decision.label}`} subtitle="Explainable, audited human review. Marking a record verified requires a real authorised source and reference.">
              <form onSubmit={submitDecision} className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Verification status">
                    <select className="input" value={decForm.status} onChange={(e) => setDecForm({ ...decForm, status: e.target.value })}>
                      {STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                    </select>
                  </Field>
                  <Field label="Reason / note (required for needs review)">
                    <input className="input" value={decForm.note} onChange={(e) => setDecForm({ ...decForm, note: e.target.value })} placeholder="Explain what was checked and decided" />
                  </Field>
                  {decForm.status === 'verified' && (
                    <>
                      <Field label="Authorised source (e.g. bank name)" hint="Only real authorised-source confirmations belong here.">
                        <input className="input" value={decForm.authorized_source} onChange={(e) => setDecForm({ ...decForm, authorized_source: e.target.value })} required />
                      </Field>
                      <Field label="Confirmation reference">
                        <input className="input" value={decForm.authorized_ref} onChange={(e) => setDecForm({ ...decForm, authorized_ref: e.target.value })} required />
                      </Field>
                    </>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  <button className="btn-primary" type="submit">Save decision</button>
                  <button className="btn-secondary" type="button" onClick={() => setDecision(null)}>Cancel</button>
                </div>
              </form>
            </Card>
          )}

          {tab === 'records' && (
            <Card title="Monthly records" subtitle="Declared revenue and operating expenses with their evidence status. A flag is a screening signal for human review, not an accusation of fraud.">
              {data.records.length ? (
                <div className="overflow-auto">
                  <table className="w-full min-w-[980px] text-sm">
                    <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Period</th><th className="pb-2 text-right">Revenue</th><th className="pb-2 text-right">Op. expenses</th><th className="pb-2 text-right">Digital inflow</th><th className="pb-2">Source</th><th className="pb-2">Status</th><th className="pb-2">Evidence</th><th className="pb-2 text-right">Action</th></tr></thead>
                    <tbody>
                      {data.records.map((r: any) => (
                        <tr key={r.record_id} className="border-t border-slate-100 align-top">
                          <td className="py-2 pr-2 font-medium">{r.period}</td>
                          <td className="py-2 pr-2 text-right">{fmtETB(r.revenue)}</td>
                          <td className="py-2 pr-2 text-right">{fmtETB(r.operating_expenses)}</td>
                          <td className="py-2 pr-2 text-right">{fmtETB(r.digital_inflow)}</td>
                          <td className="py-2 pr-2 text-xs text-slate-600">{titleCase(r.source)}</td>
                          <td className="py-2 pr-2">
                            <StatusBadge status={r.verification_status} label={r.status_label} />
                            {r.officer_note && <p className="mt-1 max-w-[180px] text-[11px] text-slate-500">{r.officer_note}</p>}
                            {r.authorized_source && <p className="mt-1 text-[11px] text-teal-700">{r.authorized_source} · {r.authorized_ref}</p>}
                          </td>
                          <td className="py-2 pr-2 text-xs text-slate-600">
                            {r.linked_documents?.length ? (
                              <ul className="space-y-0.5">
                                {r.linked_documents.map((d: any) => (
                                  <li key={d.id}>#{d.id} {titleCase(d.doc_category)} — <StatusBadge status={d.verification_status} /></li>
                                ))}
                              </ul>
                            ) : <span className="text-slate-400">No document linked</span>}
                          </td>
                          <td className="py-2 text-right">
                            <button className="btn-secondary text-xs" onClick={() => openDecision('record', r.record_id, `${r.period} record`, r.verification_status)}>Review</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <Empty title="No monthly records on file" />}
              <p className="mt-3 text-xs text-slate-500">{data.explanation}</p>
            </Card>
          )}

          {tab === 'documents' && (
            <Card title="Uploaded documents" subtitle="Review each document, compare it with the reported figures, and record a decision with reasons.">
              {data.documents.length ? (
                <div className="space-y-3">
                  {data.documents.map((d: any) => (
                    <div key={d.id} className="rounded-xl border border-slate-200 p-3">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <p className="font-semibold text-birhan-900">#{d.id} · {d.category_label}</p>
                          <p className="text-xs text-slate-500">{d.original_name} · {(d.size / 1024).toFixed(0)} KB · uploaded {fmtDate(d.uploaded_at)}</p>
                          <p className="mt-1 text-xs text-slate-600">
                            {d.period ? `Period ${d.period}` : 'No period'}
                            {d.doc_date ? ` · dated ${fmtDate(d.doc_date)}` : ''}
                            {d.stated_amount !== null && d.stated_amount !== undefined ? ` · states ${fmtETB(d.stated_amount)}` : ''}
                            {d.issuer_name ? ` · issuer: ${d.issuer_name}` : ''}
                          </p>
                          {d.notes && <p className="mt-1 text-xs text-slate-500">SME notes: {d.notes}</p>}
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge status={d.verification_status} label={d.status_label} />
                          <button className="btn-secondary text-xs" onClick={() => downloadDoc(d)}>Download</button>
                          <button className="btn-secondary text-xs" onClick={() => openDecision('doc', d.id, `document #${d.id} (${d.category_label})`, d.verification_status)}>Review decision</button>
                        </div>
                      </div>
                      <div className="mt-2 grid gap-2 text-xs text-slate-600 sm:grid-cols-2">
                        <div>
                          <p><strong>Status meaning:</strong> {d.status_description}</p>
                          {d.verification_note && <p className="mt-1"><strong>Officer note:</strong> {d.verification_note}</p>}
                          {d.verified_at && <p className="mt-1">Decision recorded {fmtDateTime(d.verified_at)}</p>}
                          {d.authorized_source && <p className="mt-1 text-teal-700">Source: {d.authorized_source} · ref {d.authorized_ref}</p>}
                          {d.request_id && <p className="mt-1">Submitted against document request #{d.request_id}</p>}
                        </div>
                        <div>
                          {(d.checks || []).length ? (
                            <ul className="list-disc space-y-0.5 pl-4 text-amber-800">
                              {d.checks.map((c: any, i: number) => (
                                <li key={i}><strong>{titleCase(c.severity || 'flag')}:</strong> {c.message}</li>
                              ))}
                            </ul>
                          ) : <p className="text-slate-400">No automatic issues flagged. Upload alone is not verification — record a decision.</p>}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : <Empty title="No documents uploaded" hint="Use Document requests to ask the business for evidence." />}
            </Card>
          )}

          {tab === 'checks' && (
            <Card title="Consistency and completeness checks" subtitle="Screening signals to guide human review. Limited formal records never automatically disqualify a business.">
              {checks.length ? (
                <div className="space-y-2">
                  {checks.map((c: any, i: number) => (
                    <div key={i} className={`flex items-start gap-2 rounded-xl border px-3 py-2 text-sm ${c.severity === 'high' ? 'border-rose-200 bg-rose-50 text-rose-800' : c.severity === 'medium' ? 'border-amber-200 bg-amber-50 text-amber-800' : 'border-slate-200 bg-slate-50 text-slate-700'}`}>
                      <span className="mt-0.5 rounded-full border border-current px-1.5 text-[10px] font-bold uppercase">{c.severity}</span>
                      <div>
                        <p>{c.message}</p>
                        <p className="mt-0.5 text-[11px] opacity-75">{titleCase(c.code)}{c.period ? ` · ${c.period}` : ''}{c.document_id ? ` · document #${c.document_id}` : ''}</p>
                      </div>
                    </div>
                  ))}
                </div>
              ) : <Empty title="No consistency issues detected" hint="This does not replace officer review of the source documents." />}
              {data.missing_months?.length > 0 && <p className="mt-3 text-xs text-slate-500">Months with no record in the last 12: {data.missing_months.join(', ')}</p>}
            </Card>
          )}

          {tab === 'requests' && (
            <div className="space-y-4">
              <Card title="Request additional documents" subtitle="The business sees this request in their alerts and Trust Center. Optional evidence cannot be made mandatory without a justified need.">
                <form onSubmit={requestDoc} className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-3">
                    <Field label="Document category">
                      <select className="input" value={reqForm.category} onChange={(e) => setReqForm({ ...reqForm, category: e.target.value })}>
                        {data.doc_categories.map((c: any) => <option key={c.key} value={c.key}>{c.label}</option>)}
                      </select>
                    </Field>
                    <Field label="Period (optional, YYYY-MM)">
                      <input className="input" placeholder="2026-01" pattern="\d{4}-\d{2}" value={reqForm.period} onChange={(e) => setReqForm({ ...reqForm, period: e.target.value })} />
                    </Field>
                    <Field label="Message to the business">
                      <input className="input" value={reqForm.message} onChange={(e) => setReqForm({ ...reqForm, message: e.target.value })} required minLength={5} placeholder="Describe what is needed and why" />
                    </Field>
                  </div>
                  <button className="btn-primary" type="submit">Send document request</button>
                </form>
              </Card>
              <Card title="Open requests" subtitle={`${data.open_requests.length} open`}>
                {data.open_requests.length ? (
                  <div className="space-y-2">
                    {data.open_requests.map((r: any) => (
                      <div key={r.id} className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-slate-200 p-3">
                        <div>
                          <p className="text-sm font-semibold text-birhan-900">{titleCase(r.category)}{r.period ? ` · ${r.period}` : ''}</p>
                          <p className="mt-0.5 text-xs text-slate-600">{r.message}</p>
                          <p className="mt-0.5 text-[11px] text-slate-500">Requested {fmtDate(r.created_at)}</p>
                        </div>
                        <button className="btn-secondary text-xs" onClick={() => cancelRequest(r.id)}>Cancel request</button>
                      </div>
                    ))}
                  </div>
                ) : <Empty title="No open document requests" />}
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  )
}
