import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Badge, Card, Empty, Field, ProgressBar, Spinner, Stat } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDateTime, fmtETB, fmtPct, riskColor, titleCase } from '../lib/format'

export default function Credit() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const params = useParams()
  const assessmentId = params.assessmentId ? Number(params.assessmentId) : null
  const isSme = user?.role === 'sme'
  const [smes, setSmes] = useState<any[] | null>(null)
  const [smeId, setSmeId] = useState<number | null>(null)
  const [assessments, setAssessments] = useState<any[]>([])
  const [selected, setSelected] = useState<any>(null)
  const [form, setForm] = useState({ requested_amount: '500000', tenor_months: '24', purpose: '', annual_rate: '14' })
  const [review, setReview] = useState({ decision: 'approved', note: '', final_amount: '', final_tenor: '' })
  const [msg, setMsg] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  const [q, setQ] = useState('')

  const loadSmes = async () => {
    const list = await api<any[]>('/smes')
    setSmes(list)
    if (isSme) setSmeId(list[0]?.id ?? null)
  }
  useEffect(() => { loadSmes().catch((e) => setError(e.message)) }, [])
  useEffect(() => {
    if (assessmentId) {
      api(`/assessments/${assessmentId}`).then((a) => { setSelected(a); if (!isSme) setSmeId(a.sme_id) }).catch((e) => setError(e.message))
    }
  }, [assessmentId])
  useEffect(() => {
    if (smeId) api(`/smes/${smeId}/assessments`).then((list) => {
      setAssessments(list)
      if (!assessmentId) setSelected(list.length ? list[list.length - 1] : null)
    }).catch(() => {})
  }, [smeId])

  const currentSme = useMemo(() => smes?.find((s) => s.id === smeId), [smes, smeId])
  const filteredSmes = useMemo(() => (smes || []).filter((s) => !q || s.business_name.toLowerCase().includes(q.toLowerCase())), [smes, q])

  const runAssessment = async (e: FormEvent) => {
    e.preventDefault(); if (!smeId) return
    setBusy(true); setError(''); setMsg('')
    try {
      const a = await api(`/smes/${smeId}/assessments`, { method: 'POST', body: JSON.stringify({ requested_amount: Number(form.requested_amount), tenor_months: Number(form.tenor_months), purpose: form.purpose, annual_rate: Number(form.annual_rate) }) })
      setSelected(a); setMsg('Assessment generated. It is a decision-support recommendation and requires officer review before any credit decision.')
      const list = await api(`/smes/${smeId}/assessments`); setAssessments(list)
      loadSmes()
    } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }

  const submitReview = async (e: FormEvent) => {
    e.preventDefault(); if (!selected) return
    setBusy(true); setError(''); setMsg('')
    try {
      const updated = await api(`/assessments/${selected.id}/review`, { method: 'POST', body: JSON.stringify({ decision: review.decision, note: review.note, final_amount: review.final_amount ? Number(review.final_amount) : null, final_tenor: review.final_tenor ? Number(review.final_tenor) : null }) })
      setSelected(updated); setMsg(`Officer review recorded: ${titleCase(updated.review_decision)}.`)
      const list = await api(`/smes/${smeId}/assessments`); setAssessments(list)
      loadSmes()
    } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }

  if (!smes) return <Spinner />
  if (!isSme && !smeId && !assessmentId) {
    return (
      <div className="space-y-4">
        <PageHeader title="Credit assessments" subtitle="Select a business to run or review an explainable assessment." />
        <Card>
          <input className="input mb-4" placeholder="Search businesses…" value={q} onChange={(e) => setQ(e.target.value)} />
          <div className="max-h-[520px] overflow-auto">
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Business</th><th className="pb-2">Verification</th><th className="pb-2 text-right">Latest score</th><th className="pb-2 text-right">PD</th><th className="pb-2">Status</th></tr></thead>
              <tbody>
                {filteredSmes.slice(0, 100).map((s) => (
                  <tr key={s.id} className="cursor-pointer border-t border-slate-100 hover:bg-slate-50" onClick={() => setSmeId(s.id)}>
                    <td className="py-2 font-medium text-birhan-800">{s.business_name}<p className="text-xs font-normal text-slate-400">{s.sector} · {s.region}</p></td>
                    <td className="py-2"><Badge value={s.verification_status} /></td>
                    <td className="py-2 text-right">{s.last_assessment ? <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${riskColor(s.last_assessment.risk_band)}`}>{s.last_assessment.credit_score} · {s.last_assessment.risk_band}</span> : '—'}</td>
                    <td className="py-2 text-right">{s.last_assessment ? `${(s.last_assessment.pd_score * 100).toFixed(1)}%` : '—'}</td>
                    <td className="py-2">{s.last_assessment ? <Badge value={s.last_assessment.status === 'reviewed' ? 'approved' : s.last_assessment.status}>{s.last_assessment.status === 'pending_review' ? 'Pending review' : titleCase(s.last_assessment.status)}</Badge> : <span className="text-xs text-slate-400">Not assessed</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Credit assessment"
        subtitle={isSme ? 'Generate an explainable assessment of your financing request. Results support — never replace — a human credit decision.' : `${currentSme?.business_name || 'Business'} · run an assessment or review the latest one.`}
        actions={!isSme && <button className="btn-secondary" onClick={() => navigate('/app/credit')}>← All businesses</button>}
      />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}

      <div className="grid gap-5 lg:grid-cols-5">
        <div className="space-y-5 lg:col-span-2">
          {!isSme && smes.length > 0 && (
            <Card title="Business">
              <select className="input" value={smeId ?? ''} onChange={(e) => { setSmeId(Number(e.target.value)); navigate('/app/credit') }}>
                {smes.map((s) => <option key={s.id} value={s.id}>{s.business_name} — {s.region}</option>)}
              </select>
              {currentSme && <p className="mt-2 text-xs text-slate-500">{currentSme.sector} · Verification: {currentSme.verification_status} · {currentSme.has_financials ? 'Financial records present' : 'No financial records'}</p>}
            </Card>
          )}
          <Card title={isSme ? 'Request a new assessment' : 'Run a new assessment'} subtitle="Uses up to 12 months of cash-flow records and your profile.">
            {currentSme && !currentSme.has_financials && <div className="mb-3"><AlertBox kind="warning">Add at least 3 months of financial records first.</AlertBox></div>}
            <form onSubmit={runAssessment} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <Field label="Amount (ETB)"><input className="input" type="number" min={1000} value={form.requested_amount} onChange={(e) => setForm({ ...form, requested_amount: e.target.value })} required /></Field>
                <Field label="Tenor (months)"><input className="input" type="number" min={3} max={120} value={form.tenor_months} onChange={(e) => setForm({ ...form, tenor_months: e.target.value })} required /></Field>
                <Field label="Indicative annual rate (%)"><input className="input" type="number" min={0} max={40} step={0.5} value={form.annual_rate} onChange={(e) => setForm({ ...form, annual_rate: e.target.value })} required /></Field>
                <Field label="Purpose"><input className="input" value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} placeholder="Working capital, equipment…" /></Field>
              </div>
              <button className="btn-primary w-full" disabled={busy || !smeId}>{busy ? 'Scoring…' : 'Run assessment'}</button>
            </form>
          </Card>
          <Card title="Assessment history" subtitle={`${assessments.length} assessment(s) for this business`}>
            {assessments.length ? (
              <ul className="max-h-72 space-y-2 overflow-auto">
                {[...assessments].reverse().map((a) => (
                  <li key={a.id}>
                    <button onClick={() => setSelected(a)} className={`w-full rounded-lg border p-3 text-left transition ${selected?.id === a.id ? 'border-birhan-500 bg-birhan-50' : 'border-slate-200 hover:bg-slate-50'}`}>
                      <div className="flex items-center justify-between"><span className="text-sm font-semibold">Score {a.credit_score} · Band {a.risk_band}</span><Badge value={a.status === 'reviewed' ? (a.review_decision || 'approved') : a.status}>{a.status === 'pending_review' ? 'Pending review' : titleCase(a.review_decision || a.status)}</Badge></div>
                      <p className="mt-1 text-xs text-slate-500">{fmtETB(a.requested_amount, true)} · {a.tenor_months} mo · {fmtDateTime(a.created_at)}</p>
                    </button>
                  </li>
                ))}
              </ul>
            ) : <Empty title="No assessments yet" />}
          </Card>
        </div>

        <div className="space-y-5 lg:col-span-3">
          {selected ? <AssessmentDetail a={selected} /> : <Card><Empty title="Select or run an assessment" hint="The full explanation will appear here." /></Card>}
          {selected && !isSme && selected.status === 'pending_review' && (
            <Card title="Officer decision" subtitle="Document your reasoning. You may approve, decline, refer or approve with conditions — overriding the model if justified.">
              <form onSubmit={submitReview} className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-3">
                  <Field label="Decision">
                    <select className="input" value={review.decision} onChange={(e) => setReview({ ...review, decision: e.target.value })}>
                      <option value="approved">Approve</option><option value="conditional">Approve with conditions</option><option value="declined">Decline</option><option value="referred">Refer</option>
                    </select>
                  </Field>
                  <Field label="Final amount (optional)"><input className="input" type="number" value={review.final_amount} onChange={(e) => setReview({ ...review, final_amount: e.target.value })} placeholder={String(selected.requested_amount)} /></Field>
                  <Field label="Final tenor (optional)"><input className="input" type="number" value={review.final_tenor} onChange={(e) => setReview({ ...review, final_tenor: e.target.value })} placeholder={String(selected.tenor_months)} /></Field>
                </div>
                <Field label="Review note (required, min 5 characters)"><textarea className="input" rows={3} required minLength={5} value={review.note} onChange={(e) => setReview({ ...review, note: e.target.value })} placeholder="Why is this decision appropriate given the factors shown?" /></Field>
                <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Record decision'}</button>
              </form>
            </Card>
          )}
          {selected && selected.status === 'reviewed' && (
            <Card title="Human decision" subtitle={`${titleCase(selected.review_decision)} · ${fmtDateTime(selected.reviewed_at)}`}>
              <p className="text-sm text-slate-700">{selected.review_note}</p>
              {(selected.final_amount || selected.final_tenor) && <p className="mt-2 text-sm font-semibold text-slate-800">Final: {selected.final_amount ? fmtETB(selected.final_amount) : '—'} over {selected.final_tenor ?? selected.tenor_months} months</p>}
            </Card>
          )}
          {isSme && selected && (
            <Card title="Next step" subtitle="If the assessment looks reasonable, find a matching financing opportunity.">
              <a href="/app/marketplace" className="btn-primary">Go to financing marketplace</a>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}

function AssessmentDetail({ a }: { a: any }) {
  const [showAll, setShowAll] = useState(false)
  const metrics = a.metrics_snapshot || {}
  const factors = showAll ? (metrics.all_factors || a.factors || []) : (a.factors || [])
  const maxImpact = Math.max(0.01, ...(metrics.all_factors || a.factors || []).map((f: any) => Math.abs(f.impact_log_odds || 0)))
  const aff = a.affordability || {}
  const dq = a.data_quality || {}
  const cf = a.cashflow_summary || {}
  return (
    <>
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Model recommendation (decision support only)</p>
            <p className="mt-1 text-lg font-bold capitalize text-slate-900">{titleCase(a.recommendation)}</p>
            <p className="mt-1 text-sm text-slate-500">{fmtETB(a.requested_amount)} over {a.tenor_months} months · {a.purpose || 'No purpose recorded'}</p>
          </div>
          <div className="text-right">
            <span className={`inline-flex h-16 w-16 items-center justify-center rounded-2xl text-2xl font-black ${riskColor(a.risk_band)}`}>{a.credit_score}</span>
            <p className="mt-1 text-xs font-semibold text-slate-500">Band {a.risk_band} · {a.risk_label} risk</p>
            <p className="text-xs text-slate-500">PD {(a.pd_score * 100).toFixed(1)}%</p>
          </div>
        </div>
        {a.narrative && <p className="mt-4 rounded-lg bg-slate-50 p-3 text-sm leading-relaxed text-slate-700">{a.narrative}</p>}
        {a.risk_flags?.length > 0 && (
          <div className="mt-3 space-y-1">
            {a.risk_flags.map((f: any, i: number) => (
              <div key={i} className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                <strong>{titleCase(f.code || f.label)}:</strong> {f.message}
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Monthly instalment" value={fmtETB(aff.monthly_instalment, true)} hint={`At ${aff.assumed_annual_rate_pct}% p.a.`} />
        <Stat label="DSCR" value={aff.dscr ?? '—'} hint={`Policy minimum ${aff.min_dscr_policy ?? 1.25}x`} tone={aff.dscr >= (aff.min_dscr_policy || 1.25) ? 'good' : 'bad'} />
        <Stat label="Monthly free cash flow" value={fmtETB(aff.monthly_free_cashflow, true)} hint="Average revenue − opex − existing repayments" />
        <Stat label="Max sustainable amount" value={fmtETB(aff.max_sustainable_amount_at_tenor, true)} hint={`At current tenor · collateral coverage ${fmtPct((aff.collateral_coverage || 0) * 100)}`} />
      </div>

      <Card title="Why this score?" subtitle="Log-odds contributions from the transparent scorecard. Positive increases risk; negative reduces it." actions={<button onClick={() => setShowAll(!showAll)} className="text-sm font-semibold text-birhan-700">{showAll ? 'Show main factors' : `Show all factors (${(metrics.all_factors || []).length})`}</button>}>
        <div className="space-y-2.5">
          {factors.map((f: any) => (
            <div key={f.feature}>
              <div className="mb-1 flex items-center justify-between gap-2 text-sm">
                <span className="font-medium text-slate-700">{f.label}</span>
                <span className="text-xs text-slate-500">{f.value} · {f.direction === 'reduces_risk' ? 'reduces risk' : f.direction === 'increases_risk' ? 'increases risk' : 'neutral'}</span>
              </div>
              <div className="flex h-2 overflow-hidden rounded-full bg-slate-100">
                <div className={`h-full ${f.impact_log_odds > 0 ? 'bg-rose-500' : 'bg-emerald-500'}`} style={{ width: `${(Math.abs(f.impact_log_odds || 0) / maxImpact) * 100}%` }} />
              </div>
            </div>
          ))}
        </div>
        <p className="mt-4 text-xs text-slate-500">
          Model {a.model_version} · synthetic training ROC-AUC {metrics.roc_auc ?? '—'} · PR-AUC {metrics.pr_auc ?? '—'} · Brier {metrics.brier ?? '—'}.
          {metrics.note ? ` ${metrics.note}` : ''} Sensitive attributes (gender, age, region) are not used as scoring features.
        </p>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Affordability & collateral" subtitle={aff.note || 'Indicative only'}>
          <dl className="space-y-2 text-sm">
            <Row k="Monthly revenue (avg)" v={fmtETB(cf.avg_monthly_revenue)} />
            <Row k="Net cash flow (avg)" v={fmtETB(cf.avg_net_cashflow)} />
            <Row k="Revenue volatility" v={fmtPct((cf.revenue_volatility || 0) * 100, 1)} />
            <Row k="Liquidity buffer" v={`${cf.liquidity_buffer_months ?? '—'} months`} />
            <Row k="Max sustainable instalment" v={fmtETB(aff.max_sustainable_instalment)} />
            <Row k="Collateral value" v={fmtETB(aff.collateral_value)} />
            <Row k="Collateral gap" v={fmtETB(aff.collateral_gap)} />
          </dl>
        </Card>
        <Card title="Data quality & fairness" subtitle="Missing or thin data lowers confidence, not automatically the score.">
          <dl className="space-y-2 text-sm">
            <Row k="Completeness" v={`${dq.completeness_pct ?? '—'}%`} />
            <Row k="Months of data" v={String(dq.months_of_data ?? '—')} />
            <Row k="Verified sources" v={dq.verified_sources?.length ? dq.verified_sources.join(', ') : 'None (self-declared)'} />
            <Row k="Quality score" v={`${dq.quality_score ?? '—'} / 100`} />
            <Row k="Consent recorded" v={dq.consent_recorded ? 'Yes' : 'No'} />
          </dl>
          {dq.notes?.length > 0 && <ul className="mt-3 space-y-1 text-xs text-amber-700">{dq.notes.map((n: string) => <li key={n}>• {n}</li>)}</ul>}
          {dq.missing?.length > 0 && <p className="mt-2 text-xs text-slate-500">Not provided (handled with neutral/low weight): {dq.missing.join(', ')}</p>}
        </Card>
      </div>
    </>
  )
}

function Row({ k, v }: { k: string; v: string }) {
  return <div className="flex justify-between gap-3 border-b border-slate-100 pb-1.5"><dt className="text-slate-500">{k}</dt><dd className="text-right font-medium text-slate-800">{v}</dd></div>
}
