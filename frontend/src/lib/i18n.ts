const dict: Record<string, { en: string; am: string }> = {
  tagline: { en: 'Financing intelligence for Ethiopia’s SMEs', am: 'የኢትዮጵያ አነስተኛና መካከለኛ ኢንተርፕራይዞች የፋይናንስ ብልህነት' },
  dashboard: { en: 'Dashboard', am: 'ዳሽቦርድ' },
  marketplace: { en: 'Financing marketplace', am: 'የፋይናንስ ገበያ' },
  applications: { en: 'Applications', am: 'ማመልከቻዎች' },
  projects: { en: 'Projects', am: 'ፕሮጀክቶች' },
  alerts: { en: 'Alerts', am: 'ማንቂያዎች' },
  credit: { en: 'Credit assessment', am: 'የብድር ግምገማ' },
  signIn: { en: 'Sign in', am: 'ግባ' },
  signOut: { en: 'Sign out', am: 'ውጣ' },
  getStarted: { en: 'Get started', am: 'ጀምር' },
}

export type Lang = 'en' | 'am'

export function getLang(): Lang {
  return (localStorage.getItem('birhan_lang') as Lang) || 'en'
}
export function setLang(lang: Lang) {
  localStorage.setItem('birhan_lang', lang)
}
export function t(key: string, lang: Lang = getLang()): string {
  const entry = dict[key]
  if (!entry) return key
  return entry[lang] || entry.en
}
