import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Badge, Card, Empty, Field, ProgressBar, Spinner } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtETB, titleCase } from '../lib/format'

export default function Marketplace() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const isSme = user?.role === 'sme'
  const [opps, setOpps] = useState<any[]>([])
  const [sme, setSme] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [active, setActive] = useState<number | null>(null)
  const [form, setForm] = useState({ amount: '', tenor: '', purpose: '', run_assessment: true })
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    (async () => {
      try {
        let smeId: number | null = null
        if (isSme) {
          const list = await api<any[]>('/smes')
          if (list[0]) { setSme(list[0]); smeId = list[0].id }
        }
        const data = await api<any[]>(`/opportunities${smeId ? `?for_sme=${smeId}` : ''}`)
        setOpps(data)
      } catch (e: any) { setError(e.message) } finally { setLoading(false) }
    })()
  }, [])

  const apply = async (e: FormEvent, opp: any) => {
    e.preventDefault(); setBusy(true); setError(''); setMsg('')
    try {
      const res = await api('/applications', { method: 'POST', body: JSON.stringify({ opportunity_id: opp.id, amount_requested: Number(form.amount), tenor_months: Number(form.tenor), purpose: form.purpose, run_assessment: form.run_assessment }) })
      setMsg(`Application ${res.ref} submitted.`)
      navigate('/app/applications')
    } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }

  if (loading) return <Spinner />

  return (
    <div className="space-y-5">
      <PageHeader title="Financing marketplace" subtitle="Browse financing opportunities, see your match score and eligibility gaps before applying. Product terms are illustrative for the prototype." />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}
      {isSme && sme && !sme.consent_given_at && <AlertBox kind="warning">You need to give data-processing consent on <a className="font-semibold underline" href="/app/profile">My business</a> before applying.</AlertBox>}
      {isSme && sme && !sme.has_financials && <AlertBox kind="warning">Add at least 3 months of financial records on <a className="font-semibold underline" href="/app/profile">My business</a> to enable assessments.</AlertBox>}
      {!opps.length && <Card><Empty title="No opportunities available" /></Card>}
      <div className="grid gap-5 lg:grid-cols-2">
        {opps.map((o) => {
          const eligible = !o.gaps || o.gaps.length === 0
          return (
            <Card key={o.id} className="flex flex-col">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900">{o.title}</h3>
                  <p className="text-xs text-slate-500">{o.provider} · {titleCase(o.program_type)}</p>
                </div>
                {o.match_score !== null && o.match_score !== undefined && (
                  <div className="w-24 text-right">
                    <p className="text-lg font-black text-birhan-700">{o.match_score}%</p>
                    <p className="text-[10px] uppercase text-slate-400">match</p>
                    <div className="mt-1"><ProgressBar value={o.match_score} /></div>
                  </div>
                )}
              </div>
              <p className="mt-3 text-sm text-slate-600">{o.description}</p>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-slate-600">
                <span className="rounded-lg bg-slate-50 p-2"><strong>{fmtETB(o.min_amount, true)} – {fmtETB(o.max_amount, true)}</strong><br />Amount</span>
                <span className="rounded-lg bg-slate-50 p-2"><strong>{o.min_tenor}–{o.max_tenor} months</strong><br />Tenor</span>
                <span className="rounded-lg bg-slate-50 p-2"><strong>{o.indicative_rate ?? '—'}% p.a.</strong><br />Indicative rate</span>
                <span className="rounded-lg bg-slate-50 p-2"><strong>{titleCase(o.collateral_requirement)}</strong><br />Collateral requirement</span>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
                <Badge value="">{o.sectors?.includes('all') ? 'All sectors' : o.sectors?.join(', ')}</Badge>
                <Badge value="">Min {o.min_months_operating} months operating</Badge>
                {o.requires_license && <Badge value="">Licence required</Badge>}
                {o.target_segments?.map((s: string) => <Badge key={s} value="">{titleCase(s)}</Badge>)}
              </div>
              {o.match_reasons?.length > 0 && (
                <div className="mt-3 rounded-lg bg-emerald-50 p-2 text-xs text-emerald-800">
                  <p className="font-semibold">Why you match</p>
                  <ul className="mt-1 space-y-0.5">{o.match_reasons.map((r: string) => <li key={r}>• {r}</li>)}</ul>
                </div>
              )}
              {!eligible && (
                <div className="mt-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-800">
                  <p className="font-semibold">Gaps to close before applying</p>
                  <ul className="mt-1 space-y-0.5">{o.gaps.map((g: string) => <li key={g}>• {g}</li>)}</ul>
                </div>
              )}
              <div className="mt-3 text-xs text-slate-500"><strong>Requirements:</strong> {o.requirements?.join(' · ')}</div>
              {isSme && (
                <div className="mt-4 border-t border-slate-100 pt-3">
                  {active === o.id ? (
                    <form onSubmit={(e) => apply(e, o)} className="space-y-3">
                      <div className="grid grid-cols-2 gap-3">
                        <Field label="Amount (ETB)"><input className="input" type="number" min={o.min_amount} max={o.max_amount} value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} required /></Field>
                        <Field label="Tenor (months)"><input className="input" type="number" min={o.min_tenor} max={o.max_tenor} value={form.tenor} onChange={(e) => setForm({ ...form, tenor: e.target.value })} required /></Field>
                      </div>
                      <Field label="Purpose (min 10 characters)"><textarea className="input" rows={2} minLength={10} value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} required /></Field>
                      <label className="flex items-center gap-2 text-sm text-slate-600"><input type="checkbox" checked={form.run_assessment} onChange={(e) => setForm({ ...form, run_assessment: e.target.checked })} /> Run a credit assessment with this application</label>
                      <div className="flex gap-2">
                        <button className="btn-primary" disabled={busy || !eligible}>{busy ? 'Submitting…' : 'Submit application'}</button>
                        <button type="button" className="btn-secondary" onClick={() => setActive(null)}>Cancel</button>
                      </div>
                    </form>
                  ) : (
                    <button className="btn-primary w-full" disabled={!eligible} onClick={() => { setActive(o.id); setForm({ amount: String(Math.min(o.max_amount, Math.max(o.min_amount, 300000))), tenor: String(Math.min(o.max_tenor, Math.max(o.min_tenor, 24))), purpose: '', run_assessment: true }) }}>
                      {eligible ? 'Apply for this opportunity' : 'Not eligible yet'}
                    </button>
                  )}
                </div>
              )}
            </Card>
          )
        })}
      </div>
    </div>
  )
}
