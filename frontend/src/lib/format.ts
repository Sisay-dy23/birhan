export const fmtETB = (n: number | null | undefined, compact = false) => {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return '—'
  if (compact) {
    const abs = Math.abs(Number(n))
    if (abs >= 1_000_000) return `ETB ${(Number(n) / 1_000_000).toFixed(1)}M`
    if (abs >= 1_000) return `ETB ${(Number(n) / 1_000).toFixed(0)}K`
  }
  return `ETB ${Number(n).toLocaleString('en-ET', { maximumFractionDigits: 0 })}`
}

export const fmtNum = (n: number | null | undefined, digits = 0) =>
  n === null || n === undefined || Number.isNaN(Number(n)) ? '—' : Number(n).toLocaleString('en-ET', { maximumFractionDigits: digits })

export const fmtPct = (n: number | null | undefined, digits = 0) =>
  n === null || n === undefined ? '—' : `${Number(n).toFixed(digits)}%`

export const fmtDate = (d: string | null | undefined) => (d ? new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '—')

export const fmtDateTime = (d: string | null | undefined) =>
  d ? new Date(d).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—'

export const titleCase = (s: string | null | undefined) =>
  (s || '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

export const SECTORS = [
  'Agriculture & Agro-processing',
  'Manufacturing & Textiles',
  'Retail & Wholesale Trade',
  'Construction & Materials',
  'Transport & Logistics',
  'Hospitality & Tourism',
  'ICT & Professional Services',
  'Health & Education Services',
]

export const REGIONS = [
  'Addis Ababa', 'Oromia', 'Amhara', 'Sidama', 'South Ethiopia', 'Southwest Ethiopia',
  'Tigray', 'Somali', 'Afar', 'Central Ethiopia', 'Benishangul-Gumuz', 'Gambella', 'Harari', 'Dire Dawa',
]

export const statusColor = (status: string | null | undefined) => {
  const s = (status || '').toLowerCase()
  if (['approved', 'verified', 'completed', 'paid', 'accepted', 'resolved', 'active'].includes(s)) return 'bg-emerald-50 text-emerald-700 border-emerald-200'
  if (['declined', 'rejected', 'missed', 'flagged', 'at_risk', 'high', 'critical', 'overdue'].includes(s)) return 'bg-rose-50 text-rose-700 border-rose-200'
  if (['under_review', 'pending', 'pending_review', 'submitted', 'info_requested', 'medium', 'late', 'acknowledged', 'conditional', 'partial'].includes(s)) return 'bg-amber-50 text-amber-700 border-amber-200'
  return 'bg-slate-100 text-slate-600 border-slate-200'
}

export const riskColor = (band: string | null | undefined) => {
  if (!band) return 'bg-slate-100 text-slate-600'
  if (band === 'A') return 'bg-emerald-100 text-emerald-800'
  if (band === 'B') return 'bg-lime-100 text-lime-800'
  if (band === 'C') return 'bg-amber-100 text-amber-800'
  if (band === 'D') return 'bg-orange-100 text-orange-800'
  return 'bg-rose-100 text-rose-800'
}
