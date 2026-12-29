// Which header link is lit (#1191, #1513, #4138). Pure, so the rule is tested without rendering the header.
// Each link opens its own page, so the route alone decides.

export type NavKey = 'home' | 'reels' | 'maps' | 'stories' | 'places' | 'search'

/** The pages behind each header link: the path itself, and everything under it. */
const SECTIONS: [NavKey, string[]][] = [
  ['reels', ['/reels']],
  ['maps', ['/maps', '/data-explorer']],
  ['stories', ['/stories', '/challenge']],
  ['places', ['/your-town', '/jurisdiction', '/this-week']],
  ['search', ['/search']],
]

/** The lit header link for `pathname`. */
export function activeNavKey(pathname: string): NavKey | null {
  const path = pathname.replace(/\/+$/, '') || '/'
  if (path === '/') return 'home'
  return SECTIONS.find(([, bases]) => bases.some((base) => path === base || path.startsWith(`${base}/`)))?.[0] ?? null
}

/** Whether `pathname` is inside the Data explorer section (lights the profile menu item, #672). */
export function isDataExplorerPath(pathname: string): boolean {
  const path = pathname.replace(/\/+$/, '') || '/'
  return path === '/data-explorer' || path.startsWith('/data-explorer/')
}
