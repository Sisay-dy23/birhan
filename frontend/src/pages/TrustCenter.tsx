import { useEffect, useMemo, useState, type FormEvent } from 'react'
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

function StatusBadge({ status, label }: { status: string; label?: string }) {
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full border px-2 py-0.5 text-[11px] font-semibold ${VERIF_CLASS[status] || 'border-slate-200 bg-slate-100 text-slate-600'}`}>
      {label || titleCase(status)}
    </span>
  )
}

export default function TrustCenter() {
  const [data, setData] = useState<any>(null)
  const [smeId, setSmeId] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [tab, setTab] = useState('overview')
  const [institutionId, setInstitutionId] = useState('')
  const [shareCats, setShareCats] = useState<string[]>(['business_profile', 'financial_records'])
  const [shareNote, setShareNote] = useState('')
  const [docForm, setDocForm] = useState({ doc_category: 'bank_statement', period: '', stated_amount: '', doc_date: '', notes: '', file: null as File | null })
  const [privacyReq, setPrivacyReq] = useState({ request_type: 'correction', note: '' })

  const load = async (id: number) => {
    setLoading(true); setError('')
    try {
      const d = await api(`/smes/${id}/privacy`)
      setData(d); setSmeId(id)
    } catch (e: any) { setError(e.message) } finally { setLoading(false) }
  }

  useEffect(() => {
    ;(async () => {
      try {
        const smes = await api<any[]>('/smes')
        if (!smes.length) { setLoading(false); return }
        setInstitutionId('')
        await load(smes[0].id)
      } catch (e: any) { setError(e.message); setLoading(false) }
    })()
  }, [])

  const catalog = data?.catalog
  const categories: any[] = catalog?.categories || []
  const purposes: any[] = catalog?.purposes || []
  const optionalPurposes = useMemo(() => purposes.filter((p) => !p.is_core), [purposes])
  const activeOptional = useMemo(() => {
    const map: Record<string, any> = {}
    for (const g of data?.consents || []) {
      if (g.status === 'granted' && g.is_optional) map[g.purpose] = g
    }
    return map
  }, [data])

  const refresh = async () => { if (smeId) await load(smeId) }

  const grantShare = async (e: FormEvent) => {
    e.preventDefault(); setError(''); setMsg('')
    if (!smeId) return
    try {
      const inst = (data?.available_institutions || []).find((i: any) => String(i.id) === institutionId)
      await api(`/smes/${smeId}/consents`, {
        method: 'POST',
        body: JSON.stringify({ purpose: 'share_with_institution', institution_id: Number(institutionId), categories: shareCats, note: shareNote || null }),
      })
      setMsg(`Sharing granted to ${inst?.name || 'the selected institution'} for the selected categories.`)
      setShareNote('')
      await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const grantPurpose = async (purpose: string) => {
    if (!smeId) return
    setError(''); setMsg('')
    const inst = (data?.available_institutions || []).find((i: any) => i.name === 'Development Bank of Ethiopia')
    try {
      const body: any = { purpose, categories: purposes.find((p) => p.key === purpose)?.categories || [] }
      if ((purposes.find((p) => p.key === purpose) || {}).requires_institution && inst) body.institution_id = inst.id
      await api(`/smes/${smeId}/consents`, { method: 'POST', body: JSON.stringify(body) })
      setMsg(`Consent recorded: ${purpose.replace(/_/g, ' ')}.`)
      await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const withdraw = async (grantId: number, label: string) => {
    if (!smeId) return
    if (!window.confirm(`Withdraw this consent? ${label}`)) return
    setError(''); setMsg('')
    try {
      await api(`/smes/${smeId}/consents/${grantId}/withdraw`, { method: 'POST' })
      setMsg('Consent withdrawn. The institution can no longer access your information under this consent.')
      await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const uploadDoc = async (e: FormEvent) => {
    e.preventDefault(); setError(''); setMsg('')
    if (!smeId || !docForm.file) { setError('Choose a PDF or image document to upload.'); return }
    try {
      const fd = new FormData()
      fd.append('file', docForm.file)
      fd.append('doc_category', docForm.doc_category)
      if (docForm.period) { fd.append('period', docForm.period); fd.append('doc_date', `${docForm.period}-28`) }
      if (docForm.stated_amount) fd.append('stated_amount', docForm.stated_amount)
      if (docForm.notes) fd.append('notes', docForm.notes)
      const res = await api(`/smes/${smeId}/documents`, { method: 'POST', body: fd })
      setMsg(res.message || 'Document uploaded.')
      setDocForm({ doc_category: docForm.doc_category, period: '', stated_amount: '', doc_date: '', notes: '', file: null })
      const input = document.getElementById('trust-doc-file') as HTMLInputElement | null
      if (input) input.value = ''
      await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const deleteDoc = async (docId: number) => {
    if (!smeId) return
    if (!window.confirm('Remove this document? This cannot be undone.')) return
    setError(''); setMsg('')
    try {
      await api(`/smes/${smeId}/documents/${docId}`, { method: 'DELETE' })
      setMsg('Document removed.'); await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const downloadDoc = async (doc: any) => {
    if (!smeId) return
    try { await downloadFile(`/smes/${smeId}/documents/${doc.id}/download`, doc.original_name || 'document') } catch (e: any) { setError(e.message) }
  }

  const submitPrivacyRequest = async (e: FormEvent) => {
    e.preventDefault(); setError(''); setMsg('')
    if (!smeId) return
    try {
      const res = await api(`/smes/${smeId}/privacy-requests`, { method: 'POST', body: JSON.stringify(privacyReq) })
      setMsg(res.message || 'Request submitted.')
      setPrivacyReq({ request_type: privacyReq.request_type, note: '' })
      await refresh()
    } catch (e: any) { setError(e.message) }
  }

  const toggleCat = (key: string) => {
    setShareCats((cur) => (cur.includes(key) ? cur.filter((c) => c !== key) : [...cur, key]))
  }

  if (loading) return <Spinner />
  if (error && !data) return <AlertBox>{error}</AlertBox>
  if (!data) return <AlertBox kind="info">Create your business profile first to see your Trust Center.</AlertBox>

  const v = data.verification
  const counts = v.statuses
  const docs: any[] = v.documents || []
  const recs: any[] = v.records || []
  const sharedInstitutionIds = new Set((data.active_sharing || []).map((s: any) => s.institution_id))

  return (
    <div className="space-y-5">
      <PageHeader
        title="Trust & Privacy Center"
        subtitle="See exactly what information Birhan holds about your business, why it is needed, who can access it, and what is independently verified. You control sharing with financing institutions."
      />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat icon="lock" label="Institutions with sharing consent" value={(data.active_sharing || []).length} hint="Only these partners can see the categories you selected." tone={(data.active_sharing || []).length ? 'default' : 'good'} />
        <Stat icon="check" label="Verified / document-supported" value={`${counts.verified}/${counts.document_supported}`} hint={`${counts.records_total} monthly record(s) on file`} tone="good" />
        <Stat icon="warn" label="Needs human review" value={counts.needs_review} hint={`${counts.self_reported} self-reported record(s)`} tone={counts.needs_review ? 'warn' : 'default'} />
        <Stat icon="reports" label="Evidence documents" value={counts.documents_total} hint={`${counts.documents_awaiting_review} awaiting officer review`} />
      </div>

      <AlertBox kind="warning">
        <strong>Tax notice:</strong> {catalog.notices.tax}
      </AlertBox>
      <AlertBox kind="info">
        <strong>Lawful disclosure:</strong> {catalog.notices.lawful_disclosure}
      </AlertBox>

      <div className="grid gap-3 sm:grid-cols-2">
        <Card title="Encryption and access controls">
          <p className="text-sm leading-relaxed text-slate-600">{catalog.notices.encryption}</p>
        </Card>
        <Card title="Purpose limitation">
          <p className="text-sm leading-relaxed text-slate-600">{catalog.notices.purpose_limitation}</p>
        </Card>
      </div>

      <Tabs
        active={tab}
        onChange={setTab}
        tabs={[
          { id: 'overview', label: 'What is collected & why' },
          { id: 'sharing', label: 'Sharing & permissions', count: (data.active_sharing || []).length },
          { id: 'documents', label: 'Evidence & verification', count: docs.length },
          { id: 'access', label: 'Access history', count: data.access_summary?.total_events || 0 },
          { id: 'rights', label: 'Your rights & retention', count: (data.privacy_requests || []).length },
        ]}
      />

      {tab === 'overview' && (
        <div className="space-y-4">
          <Card title="Information categories" subtitle="Each category explains why it is collected and whether you can decline it.">
            <div className="grid gap-3 md:grid-cols-2">
              {categories.map((c: any) => (
                <div key={c.key} className="rounded-xl border border-slate-200 bg-slate-50/60 p-3">
                  <div className="mb-1 flex items-start justify-between gap-2">
                    <p className="text-sm font-semibold text-birhan-900">{c.label}</p>
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${c.required ? 'border-birhan-200 bg-birhan-50 text-birhan-800' : 'border-teal-200 bg-teal-50 text-teal-800'}`}>{c.required ? 'Required core' : 'Optional'}</span>
                  </div>
                  <p className="text-xs leading-relaxed text-slate-600"><strong>Why:</strong> {c.why}</p>
                  {c.examples && <p className="mt-1 text-xs text-slate-500">{c.examples}</p>}
                  <p className="mt-1 text-[11px] text-slate-500">{c.retention}</p>
                </div>
              ))}
            </div>
          </Card>
          <Card title="What Birhan currently holds for your business">
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-xs uppercase text-slate-500">Monthly financial records</p><p className="text-2xl font-bold text-birhan-900">{data.collected.financial_months}</p></div>
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-xs uppercase text-slate-500">Documents on file</p><p className="text-2xl font-bold text-birhan-900">{data.collected.documents}</p></div>
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-xs uppercase text-slate-500">Retention period</p><p className="text-2xl font-bold text-birhan-900">{data.retention.months} mo</p></div>
            </div>
            <p className="mt-3 text-xs text-slate-500">{v.integration_note}</p>
          </Card>
        </div>
      )}

      {tab === 'sharing' && (
        <div className="space-y-4">
          <Card title="Institutions with access" subtitle="Sharing is specific: an institution can only see the categories you choose under your consent.">
            {(data.active_sharing || []).length ? (
              <div className="space-y-2">
                {data.active_sharing.map((s: any) => (
                  <div key={s.grant_id} className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-slate-200 p-3">
                    <div>
                      <p className="font-semibold text-birhan-900">{s.institution_name} <span className="ml-1 text-xs font-normal text-slate-500">({titleCase(s.institution_kind || 'partner')})</span></p>
                      <p className="mt-1 text-xs text-slate-600">Categories: {(s.category_labels || []).join(', ')}</p>
                      <p className="mt-0.5 text-[11px] text-slate-500">Granted {fmtDate(s.granted_at)} · statement v{s.statement_version}</p>
                    </div>
                    <button className="btn-secondary text-xs" onClick={() => withdraw(s.grant_id, `${s.institution_name} · ${(s.category_labels || []).join(', ')}`)}>Withdraw sharing</button>
                  </div>
                ))}
              </div>
            ) : (
              <Empty title="No institution currently has access" hint="You decide whether and with whom to share your information." />
            )}
          </Card>

          <Card title="Grant sharing to a specific institution" subtitle="Choose the exact institution and the categories it may see.">
            <form onSubmit={grantShare} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Institution that will receive information">
                  <select className="input" value={institutionId} onChange={(e) => setInstitutionId(e.target.value)} required>
                    <option value="">Select an institution…</option>
                    {(data.available_institutions || []).map((i: any) => (
                      <option key={i.id} value={i.id}>{i.name} ({titleCase(i.kind)})</option>
                    ))}
                  </select>
                </Field>
                <Field label="Purpose of sharing (optional note)">
                  <input className="input" value={shareNote} onChange={(e) => setShareNote(e.target.value)} placeholder="e.g. Working capital application" />
                </Field>
              </div>
              <div>
                <p className="label">Categories to share</p>
                <div className="grid gap-1.5 sm:grid-cols-2">
                  {categories.map((c: any) => (
                    <label key={c.key} className="flex items-start gap-2 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm">
                      <input type="checkbox" className="mt-1" checked={shareCats.includes(c.key)} onChange={() => toggleCat(c.key)} />
                      <span>{c.label}</span>
                    </label>
                  ))}
                </div>
                <p className="mt-1 text-xs text-slate-500">Tax documents are only shared if you explicitly select them. Birhan never shares information with institutions you have not chosen.</p>
              </div>
              <button className="btn-primary" disabled={!institutionId || !shareCats.length}>Grant sharing consent</button>
            </form>
          </Card>

          <Card title="Optional connections" subtitle="These consents are optional. Withdraw them at any time.">
            <div className="space-y-2">
              {optionalPurposes.filter((p) => p.key !== 'share_with_institution').map((p) => {
                const granted = activeOptional[p.key]
                return (
                  <div key={p.key} className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-slate-200 p-3">
                    <div className="max-w-2xl">
                      <p className="text-sm font-semibold text-birhan-900">{p.label}
                        {p.availability !== 'available' && <span className="ml-2 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">No live integration connected</span>}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-600">{p.description}</p>
                    </div>
                    {granted ? (
                      <button className="btn-secondary text-xs" onClick={() => withdraw(granted.id, p.label)}>Withdraw</button>
                    ) : (
                      <button className="btn-secondary text-xs" onClick={() => grantPurpose(p.key)}>Grant consent</button>
                    )}
                  </div>
                )
              })}
            </div>
          </Card>

          <Card title="Consent history" subtitle="Full record of every consent decision and withdrawal.">
            <div className="overflow-auto">
              <table className="w-full min-w-[760px] text-sm">
                <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Purpose</th><th className="pb-2">Institution</th><th className="pb-2">Categories</th><th className="pb-2">Status</th><th className="pb-2">Granted</th><th className="pb-2">Withdrawn</th></tr></thead>
                <tbody>
                  {(data.consents || []).map((g: any) => (
                    <tr key={g.id} className="border-t border-slate-100">
                      <td className="py-2 pr-2 font-medium">{g.purpose_label}{g.note && <p className="text-xs font-normal text-slate-500">{g.note}</p>}</td>
                      <td className="py-2 pr-2 text-slate-600">{g.institution_name || '—'}</td>
                      <td className="py-2 pr-2 text-xs text-slate-600">{(g.category_labels || []).join(', ') || '—'}</td>
                      <td className="py-2 pr-2"><Badge value={g.status === 'granted' ? 'approved' : 'declined'}>{titleCase(g.status)}</Badge></td>
                      <td className="py-2 pr-2 text-xs text-slate-500">{fmtDate(g.granted_at)}</td>
                      <td className="py-2 text-xs text-slate-500">{g.withdrawn_at ? fmtDate(g.withdrawn_at) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {tab === 'documents' && (
        <div className="space-y-4">
          <AlertBox kind="info">
            <strong>How verification works:</strong> Uploading a document never makes information “independently verified”. A record is only labelled <em>Verified</em> when a real authorised source (for example a bank confirmation reference) confirms it. Documents reviewed by an officer without source confirmation are <em>Document-supported</em>. {v.disclaimer}
          </AlertBox>

          <Card title="Financial records — verification status" subtitle={`${counts.records_total} monthly record(s)`}>
            {recs.length ? (
              <div className="overflow-auto">
                <table className="w-full min-w-[820px] text-sm">
                  <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Period</th><th className="pb-2 text-right">Revenue</th><th className="pb-2 text-right">Op. expenses</th><th className="pb-2">Source</th><th className="pb-2">Verification</th><th className="pb-2">Linked documents</th></tr></thead>
                  <tbody>
                    {recs.map((r: any) => (
                      <tr key={r.record_id} className="border-t border-slate-100">
                        <td className="py-2 font-medium">{r.period}</td>
                        <td className="py-2 text-right">{fmtETB(r.revenue)}</td>
                        <td className="py-2 text-right">{fmtETB(r.operating_expenses)}</td>
                        <td className="py-2 text-xs text-slate-600">{titleCase(r.source)}</td>
                        <td className="py-2">
                          <StatusBadge status={r.verification_status} label={r.status_label} />
                          {r.officer_note && <p className="mt-1 max-w-xs text-[11px] text-slate-500">{r.officer_note}</p>}
                        </td>
                        <td className="py-2 text-xs text-slate-500">{r.linked_documents?.length ? r.linked_documents.map((d: any) => `#${d.id} ${d.doc_category}`).join(', ') : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Empty title="No financial records yet" hint="Add monthly figures under My business → Cash-flow & financials." />}
          </Card>

          <Card title="Upload supporting evidence" subtitle="PDF, PNG, JPEG or WebP up to 8 MB. Files are encrypted when stored. Bank statements, receipts and licences are optional; tax documents are optional and never sent to tax authorities.">
            <form onSubmit={uploadDoc} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Field label="Document type">
                  <select className="input" value={docForm.doc_category} onChange={(e) => setDocForm({ ...docForm, doc_category: e.target.value })}>
                    {(v.doc_categories || []).map((c: any) => <option key={c.key} value={c.key}>{c.label}</option>)}
                  </select>
                </Field>
                <Field label="Period covered (optional)" hint="YYYY-MM, links to a monthly record">
                  <input className="input" placeholder="2026-01" pattern="\d{4}-\d{2}" value={docForm.period} onChange={(e) => setDocForm({ ...docForm, period: e.target.value })} />
                </Field>
                <Field label="Amount stated (optional, ETB)">
                  <input className="input" type="number" min="0" value={docForm.stated_amount} onChange={(e) => setDocForm({ ...docForm, stated_amount: e.target.value })} />
                </Field>
                <Field label="Document file">
                  <input id="trust-doc-file" className="input" type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" onChange={(e) => setDocForm({ ...docForm, file: e.target.files?.[0] || null })} required />
                </Field>
              </div>
              <Field label="Notes (optional)">
                <input className="input" value={docForm.notes} onChange={(e) => setDocForm({ ...docForm, notes: e.target.value })} placeholder="e.g. January bank statement summary" />
              </Field>
              <button className="btn-primary" type="submit">Upload encrypted document</button>
            </form>
          </Card>

          <Card title="Documents on file" subtitle={`${docs.length} document(s)`}>
            {docs.length ? (
              <div className="overflow-auto">
                <table className="w-full min-w-[860px] text-sm">
                  <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Document</th><th className="pb-2">Period / date</th><th className="pb-2 text-right">Stated amount</th><th className="pb-2">Verification</th><th className="pb-2">Checks</th><th className="pb-2 text-right">Actions</th></tr></thead>
                  <tbody>
                    {docs.map((d: any) => (
                      <tr key={d.id} className="border-t border-slate-100">
                        <td className="py-2 pr-2">
                          <p className="font-medium text-birhan-900">#{d.id} · {d.category_label}</p>
                          <p className="text-xs text-slate-500">{d.original_name} · {(d.size / 1024).toFixed(0)} KB</p>
                        </td>
                        <td className="py-2 pr-2 text-xs text-slate-600">{d.period || '—'}{d.doc_date ? ` · ${fmtDate(d.doc_date)}` : ''}</td>
                        <td className="py-2 pr-2 text-right">{d.stated_amount !== null && d.stated_amount !== undefined ? fmtETB(d.stated_amount) : '—'}</td>
                        <td className="py-2 pr-2">
                          <StatusBadge status={d.verification_status} label={d.status_label} />
                          {d.verification_note && <p className="mt-1 max-w-xs text-[11px] text-slate-500">{d.verification_note}</p>}
                        </td>
                        <td className="py-2 pr-2 text-xs text-slate-600">
                          {(d.checks || []).length ? <ul className="list-disc space-y-0.5 pl-4">{d.checks.map((c: any, i: number) => <li key={i}>{c.message}</li>)}</ul> : <span className="text-slate-400">No issues flagged</span>}
                        </td>
                        <td className="py-2 text-right">
                          <div className="flex justify-end gap-1.5">
                            <button className="btn-secondary text-xs" onClick={() => downloadDoc(d)}>Download</button>
                            {['self_reported', 'needs_review'].includes(d.verification_status) && (
                              <button className="btn-secondary text-xs text-rose-700" onClick={() => deleteDoc(d.id)}>Remove</button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Empty title="No documents uploaded" hint="Statements, receipts and licences are optional and raise confidence in your figures." />}
          </Card>
        </div>
      )}

      {tab === 'access' && (
        <div className="space-y-4">
          <Card title="Access, download and sharing history" subtitle={`${data.access_summary?.total_events || 0} event(s). Every access by an officer or partner institution is recorded.`}>
            {(data.access_log || []).length ? (
              <div className="overflow-auto">
                <table className="w-full min-w-[800px] text-sm">
                  <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">When</th><th className="pb-2">Who</th><th className="pb-2">Institution</th><th className="pb-2">Action</th><th className="pb-2">Purpose</th><th className="pb-2">Resource</th></tr></thead>
                  <tbody>
                    {(data.access_log || []).map((l: any) => (
                      <tr key={l.id} className="border-t border-slate-100">
                        <td className="py-2 pr-2 text-xs text-slate-500">{fmtDateTime(l.created_at)}</td>
                        <td className="py-2 pr-2 text-xs"><span className="font-medium">{l.actor_name}</span><p className="text-slate-500">{titleCase(l.actor_role)}</p></td>
                        <td className="py-2 pr-2 text-xs text-slate-600">{l.institution_name || l.organization || '—'}</td>
                        <td className="py-2 pr-2 text-xs font-medium text-birhan-800">{titleCase(l.action)}</td>
                        <td className="py-2 pr-2 text-xs text-slate-600">{titleCase(l.purpose || '—')}</td>
                        <td className="py-2 text-xs text-slate-500">{l.resource_type}{l.resource_id ? ` #${l.resource_id}` : ''}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Empty title="No access recorded yet" />}
          </Card>
        </div>
      )}

      {tab === 'rights' && (
        <div className="space-y-4">
          <Card title="Your data rights" subtitle="Subject to qualified Ethiopian legal review and applicable record-keeping duties.">
            <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-700">
              {(catalog.subject_rights || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
            </ul>
            <p className="mt-3 text-xs leading-relaxed text-slate-500">{catalog.compliance_note}</p>
          </Card>

          <Card title="Retention" subtitle={data.retention.statement}>
            <p className="text-sm text-slate-600">Business registered {fmtDate(data.retention.created_at)}. Current retention setting: <strong>{data.retention.months} months</strong>.</p>
            <p className="mt-2 text-xs text-slate-500">{catalog.notices.lawful_disclosure}</p>
          </Card>

          <Card title="Request a correction, restriction, access or erasure review" subtitle="A person reviews every request. Erasure may be limited where Birhan has a legal duty to retain records.">
            <form onSubmit={submitPrivacyRequest} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-[220px_1fr]">
                <Field label="Request type">
                  <select className="input" value={privacyReq.request_type} onChange={(e) => setPrivacyReq({ ...privacyReq, request_type: e.target.value })}>
                    <option value="correction">Correct inaccurate information</option>
                    <option value="access">Access my information</option>
                    <option value="restriction">Restrict use while disputed</option>
                    <option value="erasure">Request erasure (subject to legal duties)</option>
                    <option value="other">Other</option>
                  </select>
                </Field>
                <Field label="What should be reviewed or corrected?">
                  <textarea className="input min-h-[72px]" value={privacyReq.note} onChange={(e) => setPrivacyReq({ ...privacyReq, note: e.target.value })} required minLength={5} placeholder="Describe the record and what is inaccurate…" />
                </Field>
              </div>
              <button className="btn-primary" type="submit">Submit request</button>
            </form>
          </Card>

          <Card title="Your submitted requests">
            {(data.privacy_requests || []).length ? (
              <div className="space-y-2">
                {data.privacy_requests.map((p: any) => (
                  <div key={p.id} className="flex flex-wrap items-start justify-between gap-2 rounded-xl border border-slate-200 p-3">
                    <div>
                      <p className="text-sm font-semibold text-birhan-900">{titleCase(p.metadata?.privacy_request_type || 'request')}</p>
                      <p className="mt-0.5 text-xs text-slate-600">{p.message}</p>
                    </div>
                    <Badge value={p.status === 'resolved' ? 'approved' : 'pending_review'}>{titleCase(p.status)}</Badge>
                  </div>
                ))}
              </div>
            ) : <Empty title="No requests submitted" />}
          </Card>
        </div>
      )}
    </div>
  )
}
