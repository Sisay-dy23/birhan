import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, downloadFile } from '../lib/api'
import { AlertBox, Badge, Card, DemoBanner, Field, Spinner, Stat } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDateTime, fmtNum, titleCase } from '../lib/format'

export default function Analytics() {
  const [impact, setImpact] = useState<any>(null)
  const [credit, setCredit] = useState<any>(null)
  const [delay, setDelay] = useState<any>(null)
  const [summary, setSummary] = useState<any>(null)
  const [integrations, setIntegrations] = useState<any>(null)
  const [fairTab, setFairTab] = useState<'groups' | 'regions' | 'sectors'>('groups')
  const [fayda, setFayda] = useState({ sme_id: '', fayda_number: '' })
  const [faydaResult, setFaydaResult] = useState<any>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  useEffect(() => {
    Promise.all([
      api('/reports/impact'), api('/model/credit/card'), api('/model/delay/card'),
      api('/model/artifacts/summary'), api('/integrations/status').catch(() => null),
    ])
      .then(([i, c, d, s, integ]) => { setImpact(i); setCredit(c); setDelay(d); setSummary(s); setIntegrations(integ) })
      .catch((e) => setError(e.message))
  }, [])

  const runFayda = async () => {
    setError(''); setMsg(''); setFaydaResult(null)
    try {
      const res = await api('/integrations/fayda/check', { method: 'POST', body: JSON.stringify({ sme_id: Number(fayda.sme_id), fayda_number: fayda.fayda_number || null }) })
      setFaydaResult(res)
    } catch (e: any) { setError(e.message) }
  }

  if (error && !impact) return <AlertBox>{error}</AlertBox>
  if (!impact) return <Spinner />

  const creditMetrics = credit?.metrics?.metrics_primary || {}
  const delayMetrics = delay?.metrics?.metrics_primary || {}
  const coefs = Object.entries(credit?.metrics?.coefficients_standardised || {}).map(([feature, value]: any) => ({ feature: credit.feature_labels?.[feature] || feature.replace(/_/g, ' '), value: Number(value) })).sort((a, b) => Math.abs(b.value) - Math.abs(a.value)).slice(0, 10)
  const importances = (delay?.metrics?.feature_importance || []).slice(0, 10).map((f: any) => ({ feature: f.feature.replace(/_/g, ' '), importance: Number(f.importance) }))
  const fair = credit?.metrics?.fairness_audit || {}
  const fairRows: any[] = fair[fairTab] || []
  const dq = impact.data_quality || {}

  return (
    <div className="space-y-5">
      <PageHeader title="Reports, impact & model transparency" subtitle="Prototype analytics on synthetic demonstration data, with model cards, fairness audits, data-quality indicators and CSV exports for officers and administrators." />
      <DemoBanner />
      <AlertBox kind="warning">{impact.disclaimer}</AlertBox>
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat icon="business" label="Businesses reached" value={fmtNum(impact.reach.smes_registered)} hint={`${impact.reach.smes_verified} verified · ${impact.reach.regions_covered} regions`} />
        <Stat icon="spark" label="Underserved share" value={`${impact.reach.underserved_share_pct}%`} hint={`${impact.reach.women_owned_smes} women-owned · ${impact.reach.youth_owned_smes} youth-owned`} tone="good" />
        <Stat icon="apps" label="Applications submitted" value={fmtNum(impact.financing.applications_submitted)} hint={`${impact.financing.approved} approved · ${impact.financing.declined} declined`} />
        <Stat icon="credit" label="Approved value" value={`ETB ${(impact.financing.approved_value_etb / 1e6).toFixed(1)}M`} hint={`Disbursed ETB ${(impact.financing.disbursed_etb / 1e6).toFixed(1)}M`} />
        <Stat label="Median decision time" value={impact.credit_assessment.median_application_decision_days !== null ? `${impact.credit_assessment.median_application_decision_days} days` : '—'} hint={`${impact.credit_assessment.decided_applications} decided applications`} />
        <Stat label="Assessments completed" value={fmtNum(impact.credit_assessment.assessments_completed)} hint={`${impact.credit_assessment.smes_assessed} businesses · ${impact.credit_assessment.assessments_with_risk_flags} with risk flags`} />
        <Stat label="On-time repayment" value={`${impact.monitoring.repayment_on_time_pct}%`} hint={`${impact.monitoring.repayment_instalments_due} instalments due`} />
        <Stat label="Open high-severity alerts" value={fmtNum(impact.alerts.high_severity_open)} hint={`${impact.alerts.total} alerts total`} tone={impact.alerts.high_severity_open ? 'warn' : 'good'} />
      </div>

      <Card title="Financial data quality" subtitle={dq.note || 'Provenance of submitted monthly records across all businesses'}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Metric label="Avg quality score" value={dq.avg_quality_score ?? '—'} />
          <Metric label="Businesses with enough data" value={`${dq.smes_sufficient_for_assessment ?? '—'} / ${dq.smes_total ?? '—'}`} />
          <Metric label="Verified-source share of months" value={dq.verified_share_pct !== undefined ? `${dq.verified_share_pct}%` : '—'} />
          <Metric label="Businesses with quality flags" value={dq.smes_with_quality_checks ?? '—'} />
        </div>
        <div className="mt-3 grid gap-2 text-xs sm:grid-cols-4">
          <span className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-teal-800">Verified months: <strong>{dq.months_verified ?? 0}</strong></span>
          <span className="rounded-lg border border-gold-200 bg-gold-50 px-3 py-2 text-gold-800">Unverified declarations: <strong>{dq.months_unverified ?? 0}</strong></span>
          <span className="rounded-lg border border-birhan-200 bg-birhan-50 px-3 py-2 text-birhan-800">Estimated: <strong>{dq.months_estimated ?? 0}</strong></span>
          <span className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-rose-800">Missing months: <strong>{dq.months_missing ?? 0}</strong></span>
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Credit model card" subtitle={credit.metrics?.primary_model} actions={<Badge value="">{credit.version}</Badge>}>
          <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            <Metric label="ROC-AUC" value={creditMetrics.roc_auc} /><Metric label="PR-AUC" value={creditMetrics.pr_auc} /><Metric label="Brier" value={creditMetrics.brier} /><Metric label="Base rate" value={creditMetrics.base_rate} />
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Trained {fmtDateTime(credit.trained_at)} · synthetic rows: train {credit.metrics?.data?.n_train} / test {credit.metrics?.data?.n_test} · comparison model (HistGradientBoosting) ROC-AUC {credit.metrics?.metrics_comparison?.roc_auc}. {credit.disclaimer}
          </p>
          <h4 className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Top standardised scorecard coefficients</h4>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={coefs} layout="vertical" margin={{ left: 30 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" tick={{ fontSize: 10 }} />
              <YAxis type="category" dataKey="feature" width={150} tick={{ fontSize: 10 }} />
              <Tooltip />
              <Bar dataKey="value" name="Coefficient" radius={[0, 4, 4, 0]}>
                {coefs.map((c: any, i: number) => <Cell key={i} fill={c.value >= 0 ? '#c2413b' : '#2A9D8F'} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          {credit.limitations?.length > 0 && (
            <details className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
              <summary className="cursor-pointer font-semibold text-slate-700">Limitations & human oversight</summary>
              <ul className="mt-2 list-disc space-y-1 pl-4">{credit.limitations.map((l: string) => <li key={l}>{l}</li>)}</ul>
              {credit.oversight && <p className="mt-2"><strong>Oversight:</strong> {credit.oversight}</p>}
            </details>
          )}
        </Card>
        <Card title="Delay-risk model card" subtitle={delay.metrics?.primary_model} actions={<Badge value="">{delay.version}</Badge>}>
          <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            <Metric label="ROC-AUC" value={delayMetrics.roc_auc} /><Metric label="PR-AUC" value={delayMetrics.pr_auc} /><Metric label="Brier" value={delayMetrics.brier} /><Metric label="Delayed rate" value={delayMetrics.base_rate} />
          </div>
          <p className="mt-3 text-xs text-slate-500">Trained {fmtDateTime(delay.trained_at)} on {delay.metrics?.data?.n_total} synthetic projects, tested on {delay.metrics?.data?.n_test}. {delay.disclaimer}</p>
          <h4 className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Top feature importances</h4>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={importances} layout="vertical" margin={{ left: 30 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" tick={{ fontSize: 10 }} />
              <YAxis type="category" dataKey="feature" width={150} tick={{ fontSize: 10 }} />
              <Tooltip />
              <Bar dataKey="importance" fill="#102A43" name="Importance" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
          {delay.limitations?.length > 0 && (
            <details className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
              <summary className="cursor-pointer font-semibold text-slate-700">Limitations</summary>
              <ul className="mt-2 list-disc space-y-1 pl-4">{delay.limitations.map((l: string) => <li key={l}>{l}</li>)}</ul>
            </details>
          )}
        </Card>
      </div>

      <Card title="Fairness audit (synthetic test set)" subtitle={fair.note || 'Group outcomes are measured at a common 25% approval target. Protected attributes are excluded from model features.'}>
        <div className="mb-3 flex flex-wrap gap-1 rounded-xl bg-slate-100 p-1 text-sm">
          {(['groups', 'regions', 'sectors'] as const).map((t) => (
            <button key={t} onClick={() => setFairTab(t)} className={`rounded-lg px-3 py-1.5 font-medium ${fairTab === t ? 'bg-white text-birhan-900 shadow-sm' : 'text-slate-600'}`}>
              {t === 'groups' ? 'Ownership groups' : t === 'regions' ? 'Regions' : 'Business sectors'}
            </button>
          ))}
        </div>
        {fairRows.length ? (
          <div className="table-wrap">
            <table className="w-full min-w-[640px] text-sm">
              <thead><tr className="border-b border-slate-100 bg-slate-50/60"><th className="th px-3 pt-2">Group</th><th className="th pt-2 text-right">Applicants</th><th className="th pt-2 text-right">Mean PD</th><th className="th pt-2 text-right">Approve rate @ 25% target</th><th className="th pt-2 text-right">Actual default rate</th></tr></thead>
              <tbody>
                {fairRows.map((r: any) => (
                  <tr key={r.group} className="border-b border-slate-100 last:border-0">
                    <td className="px-3 py-2 font-medium text-slate-800">{r.group}</td>
                    <td className="py-2 text-right">{r.n}</td>
                    <td className="py-2 text-right">{r.mean_pd}</td>
                    <td className="py-2 text-right">{r.approve_rate_at_25pct ?? '—'}</td>
                    <td className="py-2 text-right">{r.actual_default_rate}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="text-sm text-slate-500">No audit rows available for this grouping.</p>}
        <p className="mt-2 text-xs text-slate-500">Protected attributes excluded from scoring: {(fair.protected_attributes_excluded || []).join(', ') || '—'}.</p>
      </Card>

      <Card title="Impact & transparency indicators" subtitle="Computed live from the demonstration database — synthetic demonstration results, not measured pilot outcomes">
        <div className="grid gap-4 md:grid-cols-3">
          <ImpactBlock title="Credit assessment" rows={[
            ['Assessments', impact.credit_assessment.assessments_completed], ['Businesses assessed', impact.credit_assessment.smes_assessed],
            ['Officer-reviewed', impact.transparency.officer_reviewed_assessments], ['Officer override rate', `${impact.transparency.officer_overrode_model_pct}%`],
            ['Reasons shown for every assessment', impact.transparency.reasons_shown_for_every_assessment ? 'Yes' : 'No'],
          ]} />
          <ImpactBlock title="Project monitoring" rows={[
            ['Projects', impact.monitoring.projects], ['Active', impact.monitoring.active_projects],
            ['With report in last 45 days', `${impact.monitoring.active_projects_with_report_last_45d_pct}%`],
            ['Evidence files', impact.monitoring.evidence_files], ['Expenses recorded', impact.monitoring.expenses_recorded],
            ['Expense flag rate', `${impact.monitoring.expense_flag_rate_pct}%`],
          ]} />
          <ImpactBlock title="Transparency & audit" rows={[
            ['Audit events', impact.transparency.audit_events], ['Alerts resolved', impact.alerts.resolved],
            ['Median acknowledge (hrs)', impact.alerts.median_ack_hours ?? '—'], ['Median resolution (days)', impact.alerts.median_resolution_days ?? '—'],
            ['Evidence files flagged', impact.monitoring.evidence_flagged],
          ]} />
        </div>
        <div className="mt-4 rounded-xl border border-gold-200 bg-gold-50 p-3 text-xs text-gold-900">
          <strong>Projected pilot targets vs measured results:</strong> the figures above are synthetic demonstration results. Planned pilot targets (for example, credit assessment time and application completion rate) are defined in the implementation and impact framework document and must be measured with DBE during a controlled pilot — no impact figure here should be cited as achieved.
        </div>
      </Card>

      {integrations && (
        <Card title="Integration readiness" subtitle={integrations.disclaimer}>
          <div className="grid gap-3 md:grid-cols-2">
            {(integrations.adapters || []).map((a: any) => (
              <div key={a.slug} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-birhan-900">{a.name}</p>
                    <p className="text-xs text-slate-500">{a.category}</p>
                  </div>
                  <Badge value="">Simulated adapter</Badge>
                </div>
                <p className="mt-2 text-sm text-slate-600">{a.description}</p>
                <dl className="mt-2 space-y-1 text-xs text-slate-500">
                  <div><dt className="inline font-semibold text-slate-600">Capabilities: </dt><dd className="inline">{a.capabilities?.join(', ')}</dd></div>
                  <div><dt className="inline font-semibold text-slate-600">Required consent: </dt><dd className="inline">{a.required_consent?.join(', ')}</dd></div>
                  <div><dt className="inline font-semibold text-slate-600">Required configuration (not set): </dt><dd className="inline">{a.required_config?.join(', ')}</dd></div>
                </dl>
              </div>
            ))}
          </div>
          <div className="mt-4 grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-3 sm:items-end">
            <Field label="SME ID for simulated Fayda format check"><input className="input" type="number" value={fayda.sme_id} onChange={(e) => setFayda({ ...fayda, sme_id: e.target.value })} placeholder="e.g. 1" /></Field>
            <Field label="Fayda number (12 digits, optional)"><input className="input" value={fayda.fayda_number} onChange={(e) => setFayda({ ...fayda, fayda_number: e.target.value })} placeholder="123456789012" /></Field>
            <button className="btn-secondary" disabled={!fayda.sme_id} onClick={runFayda}>Run simulated format check</button>
          </div>
          {faydaResult && (
            <div className="mt-3">
              <AlertBox kind="info">
                <strong>Simulated response (not a live Fayda check):</strong> {faydaResult.note}
                <ul className="mt-1 list-disc pl-4 text-xs">{(faydaResult.checks || []).map((c: any, i: number) => <li key={i}>{c.check}: {c.passed === true ? 'passed' : c.passed === false ? 'failed' : c.detail || 'not performed'}</li>)}</ul>
              </AlertBox>
            </div>
          )}
        </Card>
      )}

      <Card title="Export data" subtitle="CSV exports for further analysis (synthetic demonstration data)">
        <div className="flex flex-wrap gap-2">
          {['smes', 'applications', 'projects', 'assessments', 'alerts'].map((ds) => (
            <button key={ds} className="btn-secondary" onClick={() => downloadFile(`/reports/export/${ds}`, `birhan_${ds}_demo.csv`)}>Download {titleCase(ds)} CSV</button>
          ))}
        </div>
      </Card>

      {summary && (
        <p className="text-xs text-slate-500">
          Models trained {new Date(summary.trained_at).toLocaleString()} · versions {Object.values(summary.versions || {}).join(', ')} · {summary.data_disclaimer}
        </p>
      )}
    </div>
  )
}

function Metric({ label, value }: { label: string; value: any }) {
  return <div className="rounded-lg bg-slate-50 p-3"><p className="text-[11px] uppercase text-slate-500">{label}</p><p className="text-lg font-bold text-birhan-900">{value ?? '—'}</p></div>
}
function ImpactBlock({ title, rows }: { title: string; rows: [string, any][] }) {
  return (
    <div className="rounded-xl border border-slate-200 p-4">
      <h4 className="mb-2 text-sm font-semibold text-birhan-900">{title}</h4>
      <dl className="space-y-1.5 text-sm">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-2 border-b border-slate-100 pb-1"><dt className="text-slate-500">{k}</dt><dd className="font-medium text-slate-800">{v}</dd></div>)}
      </dl>
    </div>
  )
}
