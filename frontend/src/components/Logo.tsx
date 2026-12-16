import { useId } from 'react'

/**
 * Birhan brand mark — a monogram "B" drawn as two rising ribbons
 * (gold above, teal below) with a light spark: light + growth + finance.
 */
export function Logo({ size = 'md' }: { size?: 'sm' | 'md' | 'lg' | 'xl' }) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, '')
  const dim = size === 'xl' ? 'h-14 w-14' : size === 'lg' ? 'h-11 w-11' : size === 'sm' ? 'h-7 w-7' : 'h-8 w-8'
  return (
    <span className={`inline-flex ${dim} shrink-0`} aria-label="Birhan logo">
      <svg viewBox="0 0 64 64" className="h-full w-full" role="img" aria-hidden="true">
        <defs>
          <linearGradient id={`tile-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#0B2136" />
            <stop offset="1" stopColor="#1B4568" />
          </linearGradient>
          <linearGradient id={`upper-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#F7D98B" />
            <stop offset="1" stopColor="#E8B84A" />
          </linearGradient>
          <linearGradient id={`lower-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#63C6B8" />
            <stop offset="1" stopColor="#2A9D8F" />
          </linearGradient>
          <linearGradient id={`spark-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#FFFFFF" />
            <stop offset="1" stopColor="#F3CE74" />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#tile-${uid})`} />
        <rect x="2.5" y="2.5" width="59" height="59" rx="15.5" fill="none" stroke="#E8B84A" strokeOpacity="0.38" strokeWidth="1" />
        <path d="M20 15.5 V49" fill="none" stroke="#F4F7FA" strokeWidth="5.6" strokeLinecap="round" />
        <path d="M20 18.5 C30.5 13.8 42.5 16.8 42 25.4 C41.5 32.4 31 33.2 23 33" fill="none" stroke={`url(#upper-${uid})`} strokeWidth="5.6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M20 34.2 C33.5 32.8 46.2 37 45.2 45 C44.2 52.4 32 54.2 21 50" fill="none" stroke={`url(#lower-${uid})`} strokeWidth="5.6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M48.2 6.8 L49.8 11.2 L54.2 12.8 L49.8 14.4 L48.2 18.8 L46.6 14.4 L42.2 12.8 L46.6 11.2 Z" fill={`url(#spark-${uid})`} />
      </svg>
    </span>
  )
}
