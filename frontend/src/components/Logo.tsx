import { useId } from 'react'

/**
 * Birhan brand mark — "Dawn over the growth curve".
 * Birhan (ብርሃን) means light / dawn: a golden sun with rays rising over an
 * ascending teal curve of business growth, ending in a spark of light.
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
          <linearGradient id={`sun-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#FCE7A8" />
            <stop offset="1" stopColor="#E8B84A" />
          </linearGradient>
          <linearGradient id={`curve-${uid}`} x1="0" y1="1" x2="1" y2="0">
            <stop offset="0" stopColor="#63C6B8" />
            <stop offset="1" stopColor="#2A9D8F" />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#tile-${uid})`} />
        <rect x="2.5" y="2.5" width="59" height="59" rx="15.5" fill="none" stroke="#E8B84A" strokeOpacity="0.35" strokeWidth="1" />
        {/* ground beneath the growth curve */}
        <path d="M10 51 C22 51 28 48 34 42 C40 36 46 34 54 34 L54 57.5 L10 57.5 Z" fill="#2A9D8F" fillOpacity="0.16" />
        {/* sun rays: clarity and explainable insight */}
        <g stroke="#F6D27A" strokeWidth="2.6" strokeLinecap="round">
          <line x1="30" y1="10.5" x2="30" y2="6" />
          <line x1="38.68" y1="13.66" x2="41.57" y2="10.21" />
          <line x1="21.32" y1="13.66" x2="18.43" y2="10.21" />
          <line x1="43.04" y1="20.5" x2="47.39" y2="19.34" />
          <line x1="16.96" y1="20.5" x2="12.61" y2="19.34" />
        </g>
        {/* rising sun */}
        <circle cx="30" cy="24" r="9.5" fill={`url(#sun-${uid})`} />
        <circle cx="27.2" cy="21.2" r="2.6" fill="#FFFFFF" fillOpacity="0.35" />
        {/* ascending growth curve */}
        <path d="M10 51 C22 51 28 48 34 42 C40 36 46 34 54 34" fill="none" stroke={`url(#curve-${uid})`} strokeWidth="4" strokeLinecap="round" />
        {/* spark of light at the end of the curve */}
        <circle cx="54" cy="34" r="2.5" fill="#FCE7A8" />
      </svg>
    </span>
  )
}
