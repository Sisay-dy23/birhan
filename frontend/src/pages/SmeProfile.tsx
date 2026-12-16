import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Badge, Card, Empty, Field, QualityBadge, Spinner, Stat } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDate, fmtETB, fmtPct, REGIONS, SECTORS, titleCase } from '../lib/format'

const emptyProfile = {
  business_name: '', sector: SECTORS[0], sub_sector: '', region: REGIONS[0], city: '', woreda: '',
  established_year: 2020, employees: 1, description: '', phone: '', tin: '', license_number: '',
  has_license: false, formalization: 'semi_formal', fayda_linked: false, fayda_number: '',
  women_owned: false, youth_owned: false, owner_gender: 'unspecified', owner_age: 30, owner_experience_years: 2,
  collateral_value: 0, existing_debt: 0, existing_monthly_repayment: 0, digital_payments_share: 0.1,
  mobile_money_months: 0, savings_balance: 0, supplier_concentration: 0.3, seasonality_strength: 0.2,
}

export default function SmeProfile() {
  const { user } = useAuth()
  const { id } = useParams()
  const isStaff = user?.role !== 'sme'
  const [sme, setSme] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [form, setForm] = useState<any>(emptyProfile)
  const [fin, setFin] = useState<any[]>([])
  const [cf, setCf] = useState<any>(null)
  const [finForm, setFinForm] = useState({ period: new Date().toISOString().slice(0, 7), revenue: '', operating_expenses: '', loan_repayments: '0', cash_balance: '', digital_inflow: '0', source: 'declared' })
  const [verNote, setVerNote] = useState('')
  const [dq, setDq] = useState<any>(null)
  const [audit, setAudit] = useState<any[]>([])
  const [review, setReview] = useState({ reason: '', correction_note: '' })
  const [dqTab, setDqTab] = useState<'provenance' | 'checks'>('provenance')

  const load = async (smeId?: number) => {
    setLoading(true)
    try {
      let target = smeId
      if (!target) {
        if (isStaff) { setLoading(false); return }
        const list = await api<any[]>('/smes')
        target = list[0]?.id
      }
      if (target) {
        const [s, f, c, q, au] = await Promise.all([api(`/smes/${target}`), api(`/smes/${target}/financials`), api(`/smes/${target}/cashflow`), api(`/smes/${target}/data-quality`).catch(() => null), api(`/smes/${target}/audit`).catch(() => [])])
        setSme(s); setFin(f); setCf(c); setDq(q); setAudit(au)
        setForm({ ...emptyProfile, ...Object.fromEntries(Object.keys(emptyProfile).map((k) => [k, s[k] ?? emptyProfile[k as keyof typeof emptyProfile]])) })
        setVerNote(s.verification_notes || '')
      } else {
        setSme(null)
      }
    } catch (e: any) { setError(e.message) } finally { setLoading(false) }
  }

  useEffect(() => { load(id ? Number(id) : undefined) }, [id])

  const set = (k: string, v: any) => setForm((f: any) => ({ ...f, [k]: v }))

  const save = async (e: FormEvent) => {
    e.preventDefault(); setError(''); setMsg('')
    try {
      const payload = { ...form }
      const saved = sme ? await api(`/smes/${sme.id}`, { method: 'PATCH', body: JSON.stringify(payload) }) : await api('/smes', { method: 'POST', body: JSON.stringify(payload) })
      setSme(saved); setMsg(sme ? 'Business profile updated.' : 'Business profile created. Record your consent and add monthly financials to run an assessment.')
      if (!sme) load(saved.id)
      const c = await api(`/smes/${saved.id}/cashflow`); setCf(c)
    } catch (e: any) { setError(e.message) }
  }

  const giveConsent = async () => {
    if (!sme) return
    try { const s = await api(`/smes/${sme.id}/consent`, { method: 'POST', body: JSON.stringify({ credit_assessment: true, project_monitoring: true, data_retention_months: 84 }) }); setSme(s); setMsg('Consent recorded with timestamp.') } catch (e: any) { setError(e.message) }
  }

  const verify = async (decision: string) => {
    if (!sme) return
    try { const s = await api(`/smes/${sme.id}/verification`, { method: 'PATCH', body: JSON.stringify({ decision, notes: verNote }) }); setSme(s); setMsg(`Verification set to ${decision}.`) } catch (e: any) { setError(e.message) }
  }

  const addFin = async (e: FormEvent) => {
    e.preventDefault(); setError(''); setMsg('')
    if (!sme) return
    try {
      await api(`/smes/${sme.id}/financials`, { method: 'POST', body: JSON.stringify({ ...finForm, revenue: Number(finForm.revenue), operating_expenses: Number(finForm.operating_expenses), loan_repayments: Number(finForm.loan_repayments), cash_balance: Number(finForm.cash_balance), digital_inflow: Number(finForm.digital_inflow) }) })
      setMsg('Financial record saved.'); load(sme.id)
    } catch (e: any) { setError(e.message) }
  }

  const delFin = async (rid: number) => {
    if (!sme) return
    try { await api(`/smes/${sme.id}/financials/${rid}`, { method: 'DELETE' }); load(sme.id) } catch (e: any) { setError(e.message) }
  }

  const requestReview = async (e: FormEvent) => {
    e.preventDefault(); if (!sme) return
    setError(''); setMsg('')
    try {
      const res = await api(`/smes/${sme.id}/review-request`, { method: 'POST', body: JSON.stringify({ assessment_id: sme.last_assessment?.id ?? null, reason: review.reason, correction_note: review.correction_note || null }) })
      setMsg(res.message || 'Human review requested.'); setReview({ reason: '', correction_note: '' })
      const au = await api(`/smes/${sme.id}/audit`).catch(() => []); setAudit(au)
    } catch (e: any) { setError(e.message) }
  }

  const SOURCE_LABEL: Record<string, string> = { declared: 'Self-declared', bank_statement: 'Bank statement', mobile_money: 'Mobile money', assessor: 'Officer assessment' }

  if (loading) return <Spinner />
  if (isStaff && !sme) return <AlertBox>Choose a business from the Businesses list.</AlertBox>

  const editable = !isStaff || user?.role === 'admin'
  const forecast = cf?.forecast || []

  return (
    <div className="space-y-5">
      <PageHeader
        title={sme ? sme.business_name : 'Create your business profile'}
        subtitle={sme ? `${sme.sector} · ${sme.city}, ${sme.region}${sme.owner_name ? ` · Owner: ${sme.owner_name}` : ''}` : 'This profile feeds your credit assessment and eligibility matching. All fields can be updated later.'}
        actions={sme ? <Badge value={sme.verification_status}>Verification: {titleCase(sme.verification_status)}</Badge> : undefined}
      />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}

      {sme && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat icon="lock" label="Consent to data processing" value={sme.consent_given_at ? 'Recorded' : 'Not given'} hint={sme.consent_given_at ? fmtDate(sme.consent_given_at) : 'Required before applying'} tone={sme.consent_given_at ? 'good' : 'warn'} />
          <Stat icon="reports" label="Financial records" value={fin.length} hint={cf?.latest_period ? `Latest ${cf.latest_period}` : 'No records'} />
          <Stat icon="check" label="Data quality score" value={dq?.score ?? '—'} hint={dq ? `${dq.months_available} month(s) in window` : 'Self-declared only'} />
          <Stat icon="credit" label="Latest assessment" value={sme.last_assessment?.credit_score ?? '—'} hint={sme.last_assessment ? `Band ${sme.last_assessment.risk_band} · ${titleCase(sme.last_assessment.recommendation)}` : 'Not assessed yet'} />
        </div>
      )}

      {sme && !sme.consent_given_at && !isStaff && (
        <Card title="Data processing consent" subtitle="Birhan uses your data for credit assessment and project monitoring only. You can request export or correction.">
          <button onClick={giveConsent} className="btn-primary">Give consent for credit assessment & project monitoring</button>
        </Card>
      )}

      {isStaff && sme && (
        <Card title="Verification review" subtitle="Check licence, TIN, Fayda linkage and site visit notes before marking verified.">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1"><Field label="Verification notes"><textarea className="input" rows={2} value={verNote} onChange={(e) => setVerNote(e.target.value)} /></Field></div>
            <div className="flex gap-2">
              <button onClick={() => verify('verified')} className="btn-primary">Mark verified</button>
              <button onClick={() => verify('rejected')} className="btn-danger">Reject</button>
              <button onClick={() => verify('pending')} className="btn-secondary">Pending</button>
            </div>
          </div>
        </Card>
      )}

      {sme && dq && (
        <Card
          title="Financial data quality & provenance"
          subtitle={dq.explanation}
          actions={<span className="rounded-full border border-birhan-200 bg-birhan-50 px-3 py-1 text-xs font-bold text-birhan-800">Quality score {dq.score}/100</span>}
        >
          <div className="grid gap-3 sm:grid-cols-4">
            {([['verified', 'Verified source', 'text-teal-700'], ['unverified', 'Unverified declaration', 'text-birhan-700'], ['estimated', 'Estimated', 'text-gold-700'], ['missing', 'Missing months', 'text-rose-700']] as const).map(([key, label, tone]) => (
              <div key={key} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                <p className={`text-2xl font-bold ${tone}`}>{dq.summary?.[key] ?? 0}</p>
                <p className="text-xs text-slate-500">{label}</p>
              </div>
            ))}
          </div>
          <div className="mt-4 flex gap-1 rounded-xl bg-slate-100 p-1 text-sm">
            <button onClick={() => setDqTab('provenance')} className={`rounded-lg px-3 py-1.5 font-medium ${dqTab === 'provenance' ? 'bg-white text-birhan-900 shadow-sm' : 'text-slate-600'}`}>Month-by-month provenance</button>
            <button onClick={() => setDqTab('checks')} className={`rounded-lg px-3 py-1.5 font-medium ${dqTab === 'checks' ? 'bg-white text-birhan-900 shadow-sm' : 'text-slate-600'}`}>Checks & inconsistencies ({dq.checks?.length || 0})</button>
          </div>
          {dqTab === 'provenance' ? (
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
              {(dq.provenance || []).map((p: any) => (
                <div key={p.period} className="rounded-lg border border-slate-200 p-2.5">
                  <p className="text-xs font-semibold text-slate-700">{p.period}</p>
                  <div className="mt-1"><QualityBadge status={p.status} /></div>
                  {p.revenue !== null && p.revenue !== undefined && <p className="mt-1 text-xs text-slate-500">Revenue {fmtETB(p.revenue, true)}</p>}
                </div>
              ))}
            </div>
          ) : (
            <div className="mt-3 space-y-2">
              {dq.checks?.length ? dq.checks.map((c: any, i: number) => (
                <AlertBox key={i} kind={c.severity === 'high' ? 'error' : c.severity === 'medium' ? 'warning' : 'info'}>
                  <strong>{titleCase(c.code)}:</strong> {c.message}
                </AlertBox>
              )) : <Empty title="No inconsistencies detected" hint="Checks cover missing months, unusual swings, conflicting sources and round-figure estimates." />}
            </div>
          )}
          {dq.note && <p className="mt-3 text-xs text-slate-500">{dq.note}</p>}
          {dq.sufficient_for_assessment === false && <div className="mt-3"><AlertBox kind="info">Not enough records for a reliable assessment yet. Unverified declarations are accepted; bank or mobile-money statements are optional and only raise confidence.</AlertBox></div>}
        </Card>
      )}

      {sme && !isStaff && (
        <Card title="Correct information or request human review" subtitle="You can correct your profile and financial records at any time, or ask a credit officer to review an assessment.">
          <form onSubmit={requestReview} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Why are you requesting a review?"><input className="input" value={review.reason} onChange={(e) => setReview({ ...review, reason: e.target.value })} required minLength={5} placeholder="e.g. A revenue entry for March is incorrect" /></Field>
              <Field label="Correction details (optional)"><input className="input" value={review.correction_note} onChange={(e) => setReview({ ...review, correction_note: e.target.value })} placeholder="What should the officer know?" /></Field>
            </div>
            <button className="btn-secondary" disabled={!sme.last_assessment && !review.reason}>Send review request</button>
            <p className="text-xs text-slate-500">A request asks a person to check the information. It is not a credit decision and does not change your score automatically.</p>
          </form>
        </Card>
      )}

      {(!sme || editable) && (
        <form onSubmit={save} className="card space-y-5">
          <h3 className="text-base font-semibold">{sme ? 'Business profile' : 'New business profile'}</h3>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Field label="Business name"><input className="input" value={form.business_name} onChange={(e) => set('business_name', e.target.value)} required /></Field>
            <Field label="Sector"><select className="input" value={form.sector} onChange={(e) => set('sector', e.target.value)}>{SECTORS.map((s) => <option key={s}>{s}</option>)}</select></Field>
            <Field label="Sub-sector"><input className="input" value={form.sub_sector || ''} onChange={(e) => set('sub_sector', e.target.value)} /></Field>
            <Field label="Region"><select className="input" value={form.region} onChange={(e) => set('region', e.target.value)}>{REGIONS.map((r) => <option key={r}>{r}</option>)}</select></Field>
            <Field label="City / town"><input className="input" value={form.city} onChange={(e) => set('city', e.target.value)} required /></Field>
            <Field label="Woreda / kebele"><input className="input" value={form.woreda || ''} onChange={(e) => set('woreda', e.target.value)} /></Field>
            <Field label="Established year"><input className="input" type="number" value={form.established_year} onChange={(e) => set('established_year', Number(e.target.value))} /></Field>
            <Field label="Employees"><input className="input" type="number" min={1} value={form.employees} onChange={(e) => set('employees', Number(e.target.value))} /></Field>
            <Field label="Phone"><input className="input" value={form.phone || ''} onChange={(e) => set('phone', e.target.value)} /></Field>
            <Field label="TIN"><input className="input" value={form.tin || ''} onChange={(e) => set('tin', e.target.value)} /></Field>
            <Field label="Business licence number"><input className="input" value={form.license_number || ''} onChange={(e) => set('license_number', e.target.value)} /></Field>
            <Field label="Formalisation">
              <select className="input" value={form.formalization} onChange={(e) => set('formalization', e.target.value)}>
                <option value="formal">Formal</option><option value="semi_formal">Semi-formal</option><option value="informal">Informal</option>
              </select>
            </Field>
            <Field label="Fayda number"><input className="input" value={form.fayda_number || ''} onChange={(e) => set('fayda_number', e.target.value)} placeholder="FYD-…" /></Field>
            <Field label="Owner gender"><select className="input" value={form.owner_gender} onChange={(e) => set('owner_gender', e.target.value)}><option value="female">Female</option><option value="male">Male</option><option value="unspecified">Prefer not to say</option></select></Field>
            <Field label="Owner age"><input className="input" type="number" value={form.owner_age ?? 30} onChange={(e) => set('owner_age', Number(e.target.value))} /></Field>
            <Field label="Owner experience (years)"><input className="input" type="number" value={form.owner_experience_years} onChange={(e) => set('owner_experience_years', Number(e.target.value))} /></Field>
            <Field label="Collateral value (ETB)"><input className="input" type="number" min={0} value={form.collateral_value} onChange={(e) => set('collateral_value', Number(e.target.value))} /></Field>
            <Field label="Existing debt (ETB)"><input className="input" type="number" min={0} value={form.existing_debt} onChange={(e) => set('existing_debt', Number(e.target.value))} /></Field>
            <Field label="Existing monthly repayment (ETB)"><input className="input" type="number" min={0} value={form.existing_monthly_repayment} onChange={(e) => set('existing_monthly_repayment', Number(e.target.value))} /></Field>
            <Field label="Savings balance (ETB)"><input className="input" type="number" min={0} value={form.savings_balance} onChange={(e) => set('savings_balance', Number(e.target.value))} /></Field>
            <Field label="Digital payments share" hint={`${Math.round((form.digital_payments_share || 0) * 100)}% of sales received digitally`}>
              <input className="w-full" type="range" min={0} max={1} step={0.05} value={form.digital_payments_share} onChange={(e) => set('digital_payments_share', Number(e.target.value))} />
            </Field>
            <Field label="Months using mobile money"><input className="input" type="number" min={0} value={form.mobile_money_months} onChange={(e) => set('mobile_money_months', Number(e.target.value))} /></Field>
            <Field label="Largest supplier share" hint={`${Math.round((form.supplier_concentration || 0) * 100)}%`}>
              <input className="w-full" type="range" min={0} max={1} step={0.05} value={form.supplier_concentration} onChange={(e) => set('supplier_concentration', Number(e.target.value))} />
            </Field>
            <Field label="Seasonality strength" hint={`${Math.round((form.seasonality_strength || 0) * 100)}%`}>
              <input className="w-full" type="range" min={0} max={1} step={0.05} value={form.seasonality_strength} onChange={(e) => set('seasonality_strength', Number(e.target.value))} />
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!form.has_license} onChange={(e) => set('has_license', e.target.checked)} /> Has valid business licence</label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!form.fayda_linked} onChange={(e) => set('fayda_linked', e.target.checked)} /> Fayda digital ID linked</label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!form.women_owned} onChange={(e) => set('women_owned', e.target.checked)} /> Women-owned</label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!form.youth_owned} onChange={(e) => set('youth_owned', e.target.checked)} /> Youth-owned (18–35)</label>
          </div>
          <Field label="Business description"><textarea className="input" rows={3} value={form.description || ''} onChange={(e) => set('description', e.target.value)} /></Field>
          <button className="btn-primary">{sme ? 'Save changes' : 'Create business profile'}</button>
        </form>
      )}

      {sme && (
        <>
          <Card title="Monthly financial records" subtitle="Enter at least 3 months (ideally 12) of revenue, operating expenses and cash balance. Verified statements from a bank or mobile-money provider strengthen data quality.">
            {!isStaff && (
              <form onSubmit={addFin} className="mb-4 grid gap-3 rounded-xl bg-slate-50 p-4 sm:grid-cols-3 lg:grid-cols-7 lg:items-end">
                <Field label="Period"><input className="input" type="month" value={finForm.period} onChange={(e) => setFinForm({ ...finForm, period: e.target.value })} required /></Field>
                <Field label="Revenue"><input className="input" type="number" min={0} value={finForm.revenue} onChange={(e) => setFinForm({ ...finForm, revenue: e.target.value })} required /></Field>
                <Field label="Operating expenses"><input className="input" type="number" min={0} value={finForm.operating_expenses} onChange={(e) => setFinForm({ ...finForm, operating_expenses: e.target.value })} required /></Field>
                <Field label="Loan repayments"><input className="input" type="number" min={0} value={finForm.loan_repayments} onChange={(e) => setFinForm({ ...finForm, loan_repayments: e.target.value })} /></Field>
                <Field label="Cash balance"><input className="input" type="number" min={0} value={finForm.cash_balance} onChange={(e) => setFinForm({ ...finForm, cash_balance: e.target.value })} required /></Field>
                <Field label="Digital inflow"><input className="input" type="number" min={0} value={finForm.digital_inflow} onChange={(e) => setFinForm({ ...finForm, digital_inflow: e.target.value })} /></Field>
                <button className="btn-primary">Add month</button>
              </form>
            )}
            {fin.length ? (
              <div className="max-h-80 overflow-auto">
                <table className="w-full text-sm">
                  <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Period</th><th className="pb-2 text-right">Revenue</th><th className="pb-2 text-right">Opex</th><th className="pb-2 text-right">Repayments</th><th className="pb-2 text-right">Cash</th><th className="pb-2 text-right">Digital inflow</th><th className="pb-2">Source</th>{!isStaff && <th />}</tr></thead>
                  <tbody>
                    {[...fin].sort((a, b) => b.period.localeCompare(a.period)).map((r) => (
                      <tr key={r.id} className="border-t border-slate-100">
                        <td className="py-2 font-medium">{r.period}</td>
                        <td className="py-2 text-right">{fmtETB(r.revenue, true)}</td>
                        <td className="py-2 text-right">{fmtETB(r.operating_expenses, true)}</td>
                        <td className="py-2 text-right">{fmtETB(r.loan_repayments, true)}</td>
                        <td className="py-2 text-right">{fmtETB(r.cash_balance, true)}</td>
                        <td className="py-2 text-right">{fmtETB(r.digital_inflow, true)}</td>
                        <td className="py-2"><Badge value={r.source === 'declared' ? '' : 'verified'}>{SOURCE_LABEL[r.source] || titleCase(r.source)}</Badge></td>
                        {!isStaff && <td className="py-2 text-right"><button onClick={() => delFin(r.id)} className="text-xs font-semibold text-rose-600 hover:underline">Delete</button></td>}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Empty title="No financial records yet" hint="Add monthly figures above to enable cash-flow analysis." />}
          </Card>

          {cf && cf.months_available > 0 && (
            <div className="grid gap-5 lg:grid-cols-2">
              <Card title="Cash-flow analysis" subtitle="Computed from the most recent 12 records">
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <Info label="Avg monthly revenue" value={fmtETB(cf.avg_monthly_revenue, true)} />
                  <Info label="Avg net cash flow" value={fmtETB(cf.avg_net_cashflow, true)} />
                  <Info label="Revenue volatility" value={fmtPct(cf.revenue_volatility * 100, 1)} />
                  <Info label="Expense ratio" value={fmtPct(cf.avg_expense_ratio * 100, 1)} />
                  <Info label="Liquidity buffer" value={`${cf.liquidity_buffer_months} months`} />
                  <Info label="Digital share" value={fmtPct(cf.digital_share * 100, 0)} />
                </div>
                {cf.quality?.notes?.length > 0 && (
                  <ul className="mt-3 space-y-1 text-xs text-amber-700">{cf.quality.notes.map((n: string) => <li key={n}>• {n}</li>)}</ul>
                )}
              </Card>
              <Card title="3-month revenue forecast" subtitle="Indicative linear trend, bounded for stability">
                {forecast.length ? (
                  <ResponsiveContainer width="100%" height={220}>
                    <BarChart data={forecast}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                      <Tooltip formatter={(v: any) => fmtETB(Number(v))} />
                      <Bar dataKey="predicted_revenue" fill="#0d9488" radius={[4, 4, 0, 0]} name="Predicted revenue" />
                      <Bar dataKey="predicted_expenses" fill="#f59e0b" radius={[4, 4, 0, 0]} name="Predicted expenses" />
                    </BarChart>
                  </ResponsiveContainer>
                ) : <Empty title="Need at least 3 months of records for a forecast" />}
              </Card>
            </div>
          )}
        </>
      )}

      {sme && audit.length > 0 && (
        <Card title="Audit history" subtitle="Profile changes, financial records, verification, consent and assessments recorded for this business">
          <ul className="max-h-64 space-y-2 overflow-auto">
            {audit.slice(0, 25).map((a: any) => (
              <li key={a.id} className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-2 text-sm">
                <div>
                  <p className="font-medium text-slate-800">{titleCase(a.action)}</p>
                  {a.detail && Object.keys(a.detail).length > 0 && <p className="text-xs text-slate-500">{Object.entries(a.detail).slice(0, 3).map(([k, v]) => `${titleCase(k)}: ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`).join(' · ')}</p>}
                </div>
                <span className="text-xs text-slate-400">{a.actor_role ? `${titleCase(a.actor_role)} · ` : ''}{fmtDate(a.created_at)}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {isStaff && sme && (
        <Link to="/app/smes" className="btn-secondary">← Back to businesses</Link>
      )}
    </div>
  )
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
      <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-0.5 font-semibold text-slate-800">{value}</p>
    </div>
  )
}
