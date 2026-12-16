import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../lib/api'
import { AlertBox, Badge, Card, Field, Spinner, Tabs } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDateTime, titleCase } from '../lib/format'

const ROLES = ['sme', 'credit_officer', 'monitoring_officer', 'fi_partner', 'admin']

export default function Admin() {
  const [tab, setTab] = useState('users')
  const [users, setUsers] = useState<any[] | null>(null)
  const [audit, setAudit] = useState<any[]>([])
  const [system, setSystem] = useState<any>(null)
  const [privacy, setPrivacy] = useState<any>(null)
  const [form, setForm] = useState({ full_name: '', email: '', password: '', role: 'credit_officer', organization: '' })
  const [error, setError] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false)

  const load = async () => {
    try {
      const [u, a, s, p] = await Promise.all([api('/admin/users'), api('/admin/audit'), api('/admin/system'), api('/admin/privacy').catch(() => null)])
      setUsers(u); setAudit(a); setSystem(s); setPrivacy(p)
    } catch (e: any) { setError(e.message) }
  }
  useEffect(() => { load() }, [])

  const create = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError(''); setMsg('')
    try {
      await api('/admin/users', { method: 'POST', body: JSON.stringify({ ...form, organization: form.organization || null }) })
      setMsg('Staff account created.'); setForm({ full_name: '', email: '', password: '', role: 'credit_officer', organization: '' }); await load()
    } catch (err: any) { setError(err.message) } finally { setBusy(false) }
  }

  const update = async (id: number, payload: any) => {
    setError(''); setMsg('')
    try { await api(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }); setMsg('User updated.'); await load() } catch (e: any) { setError(e.message) }
  }

  if (!users) return <Spinner />

  return (
    <div className="space-y-4">
      <PageHeader title="Administration" subtitle="Manage staff accounts and roles, review the immutable audit trail, and inspect system health & data-protection settings." />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}
      <Tabs tabs={[{ id: 'users', label: 'Users', count: users.length }, { id: 'audit', label: 'Audit log', count: audit.length }, { id: 'system', label: 'System health' }, { id: 'privacy', label: 'Privacy & consent' }]} active={tab} onChange={setTab} />

      {tab === 'users' && (
        <>
          <Card title="Create staff account" subtitle="Only administrators can create staff. SME owners self-register.">
            <form onSubmit={create} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 lg:items-end">
              <Field label="Full name"><input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></Field>
              <Field label="Email"><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></Field>
              <Field label="Temporary password"><input className="input" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={8} /></Field>
              <Field label="Role"><select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>{ROLES.filter((r) => r !== 'sme').map((r) => <option key={r} value={r}>{titleCase(r)}</option>)}</select></Field>
              <Field label="Organisation"><input className="input" value={form.organization} onChange={(e) => setForm({ ...form, organization: e.target.value })} /></Field>
              <div className="lg:col-span-5"><button className="btn-primary" disabled={busy}>Create account</button></div>
            </form>
          </Card>
          <Card>
            <div className="overflow-auto">
              <table className="w-full min-w-[760px] text-sm">
                <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Name</th><th className="pb-2">Email</th><th className="pb-2">Role</th><th className="pb-2">Status</th><th className="pb-2">Created</th><th /></tr></thead>
                <tbody>
                  {users.map((u) => (
                    <tr key={u.id} className="border-t border-slate-100">
                      <td className="py-2 font-medium text-slate-800">{u.full_name}{u.organization && <p className="text-xs font-normal text-slate-400">{u.organization}</p>}</td>
                      <td className="py-2 text-slate-600">{u.email}</td>
                      <td className="py-2"><select className="rounded border border-slate-200 px-2 py-1 text-xs" value={u.role} onChange={(e) => update(u.id, { role: e.target.value })}>{ROLES.map((r) => <option key={r} value={r}>{titleCase(r)}</option>)}</select></td>
                      <td className="py-2"><Badge value={u.is_active ? 'active' : 'disabled'}>{u.is_active ? 'Active' : 'Disabled'}</Badge></td>
                      <td className="py-2 text-xs text-slate-500">{fmtDateTime(u.created_at)}</td>
                      <td className="py-2 text-right"><button className="text-xs font-semibold text-rose-600 hover:underline" onClick={() => update(u.id, { is_active: !u.is_active })}>{u.is_active ? 'Disable' : 'Enable'}</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}

      {tab === 'audit' && (
        <Card title="Audit trail" subtitle="Append-only record of security- and decision-relevant actions">
          <div className="max-h-[600px] overflow-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">When</th><th className="pb-2">Actor</th><th className="pb-2">Action</th><th className="pb-2">Entity</th><th className="pb-2">Detail</th></tr></thead>
              <tbody>
                {audit.map((a) => (
                  <tr key={a.id} className="border-t border-slate-100 align-top">
                    <td className="py-2 text-xs text-slate-500">{fmtDateTime(a.created_at)}</td>
                    <td className="py-2 text-xs"><p className="font-medium text-slate-700">{a.actor_name || 'System'}</p><p className="text-slate-400">{titleCase(a.actor_role)}</p></td>
                    <td className="py-2 font-mono text-xs text-birhan-800">{a.action}</td>
                    <td className="py-2 text-xs text-slate-600">{a.entity_type} #{a.entity_id}</td>
                    <td className="py-2 max-w-md break-words text-xs text-slate-500">{a.detail ? JSON.stringify(a.detail) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === 'system' && system && (
        <div className="grid gap-5 lg:grid-cols-2">
          <Card title="System health" subtitle={`Database dialect: ${system.database_dialect}`}>
            <dl className="space-y-1.5 text-sm">
              {Object.entries(system.counts || {}).map(([k, v]) => <div key={k} className="flex justify-between border-b border-slate-100 pb-1"><dt className="capitalize text-slate-500">{k.replace(/_/g, ' ')}</dt><dd className="font-semibold text-slate-800">{String(v)}</dd></div>)}
            </dl>
          </Card>
          <Card title="Models">
            <div className="space-y-2 text-sm">
              {Object.entries(system.models || {}).map(([k, v]: any) => <div key={k} className="rounded-lg bg-slate-50 p-2.5"><strong>{titleCase(k)}</strong><p className="text-xs text-slate-500">{typeof v === 'string' ? v : JSON.stringify(v)}</p></div>)}
            </div>
            <p className="mt-3 text-xs text-slate-500">Storage: {JSON.stringify(system.storage)}</p>
          </Card>
        </div>
      )}

      {tab === 'privacy' && (
        privacy ? (
          <div className="space-y-5">
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="card"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Consent recorded</p><p className="mt-1 text-2xl font-bold text-teal-700">{privacy.consent.consent_recorded}</p><p className="text-xs text-slate-500">of {privacy.consent.smes_total} businesses · {privacy.consent.consent_missing} missing</p></div>
              <div className="card"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Active accounts</p><p className="mt-1 text-2xl font-bold text-birhan-900">{privacy.accounts.active}</p><p className="text-xs text-slate-500">{privacy.accounts.disabled} disabled · {privacy.accounts.users} total</p></div>
              <div className="card"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Retention reviews due</p><p className="mt-1 text-2xl font-bold text-gold-700">{privacy.retention.smes_due_for_retention_review}</p><p className="text-xs text-slate-500">Default retention {privacy.policy.default_retention_months} months</p></div>
            </div>
            <div className="grid gap-5 lg:grid-cols-2">
              <Card title="Data-protection policy summary" subtitle={privacy.policy.framework}>
                <p className="text-sm text-slate-600">{privacy.policy.purpose}</p>
                <h4 className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Data-subject rights supported</h4>
                <ul className="mt-1 space-y-1 text-sm text-slate-600">{(privacy.policy.subject_rights || []).map((r: string) => <li key={r}>• {r}</li>)}</ul>
                <p className="mt-3 rounded-lg bg-amber-50 p-2 text-xs text-amber-800">{privacy.policy.residency_note}</p>
                <h4 className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Operational notes</h4>
                <ul className="mt-1 space-y-1 text-xs text-slate-600">{(privacy.operational_notes || []).map((n: string) => <li key={n}>• {n}</li>)}</ul>
              </Card>
              <Card title="Consent scope & retention review queue" subtitle="Businesses whose retention period has elapsed or needs review">
                {Object.keys(privacy.consent.scope_counts || {}).length > 0 && (
                  <div className="mb-3 flex flex-wrap gap-2">
                    {Object.entries(privacy.consent.scope_counts || {}).map(([k, v]) => (
                      <span key={k} className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-600">{titleCase(k)}: <strong>{String(v)}</strong></span>
                    ))}
                  </div>
                )}
                {privacy.retention.examples?.length ? (
                  <ul className="space-y-2 text-sm">
                    {privacy.retention.examples.map((e: any) => (
                      <li key={e.sme_id} className="flex justify-between gap-2 rounded-lg border border-slate-200 p-2.5"><span className="font-medium text-slate-800">{e.business_name}</span><span className="text-xs text-slate-500">{e.retention_months} mo · since {fmtDateTime(e.created_at)}</span></li>
                    ))}
                  </ul>
                ) : <p className="text-sm text-slate-500">No businesses are due for a retention review.</p>}
              </Card>
            </div>
            {system?.data_protection_notes && (
              <Card title="Security & protection controls">
                <ul className="space-y-1 text-sm text-slate-600">{(system.data_protection_notes || []).map((n: string) => <li key={n}>• {n}</li>)}</ul>
              </Card>
            )}
          </div>
        ) : <Spinner />
      )}
    </div>
  )
}
