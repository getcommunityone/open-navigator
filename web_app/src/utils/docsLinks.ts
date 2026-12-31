/** Absolute Docusaurus links for the Vite app (prod vs local docs origin). */

const DOCS_ORIGIN = import.meta.env.PROD
  ? 'https://www.communityone.com/docs'
  : 'http://localhost:3000/docs'

/** Build an absolute docs URL. `path` is under the docs root (e.g. `/intro`). */
export function docsUrl(path: string): string {
  const rooted = path.startsWith('/') ? path : `/${path}`
  return `${DOCS_ORIGIN}${rooted}`
}

export const DOCS_INTRO = docsUrl('/intro')

/** How we use AI, our sources and how we count: a technical page beside the Terms (#5845). */
export const HOW_WE_USE_AI_URL = docsUrl('/legal/how-we-use-ai-and-records')

/**
 * Admin app path → docs path (no `/docs` prefix; `docsUrl` adds the origin).
 * Lighthouse intentionally omitted until a dedicated page exists.
 */
export const ADMIN_GUIDE_BY_PATH: Readonly<Record<string, string>> = {
  '/admin/batch-jobs': '/development/ai-policy-analysis',
  '/admin/meeting-kinds': '/development/jev-meeting-kind-gate',
  '/admin/read-review': '/development/read-review',
  '/admin/application-links': '/development/data-center-application-links',
  '/admin/data-requests': '/development/data-requests',
  '/admin/website-lookup': '/data-sources/google-website-lookup',
  '/admin/news-refresh': '/development/news-paste-refresh',
  '/admin/jurisdiction-quality': '/data-sources/jurisdiction-website-matching',
  '/admin/story-quality': '/guides/data-stories',
}

/** Absolute Guide href for an admin pathname, or null when unmapped. */
export function adminGuideHref(pathname: string): string | null {
  const entry = Object.entries(ADMIN_GUIDE_BY_PATH).find(
    ([appPath]) => pathname === appPath || pathname.startsWith(`${appPath}/`),
  )
  return entry ? docsUrl(entry[1]) : null
}