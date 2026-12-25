import { EXPLORE_FIND_HELP_ID } from './exploreActionPhases'

/**
 * Old addresses that now open another page (#4211). Each keeps the old link's query string
 * (`state`, `city`, `q` and the rest), so a saved link opens on the same place. App.tsx draws
 * one route per row and `oldPageRedirects.test.tsx` checks every row.
 */
export interface OldPageRedirect {
  from: string
  to: string
  /** Set on the new address. */
  params?: Record<string, string>
  /** Old query name to new query name. */
  rename?: Record<string, string>
  /** Section of the new page to open on. */
  hash?: string
}

export const OLD_PAGE_REDIRECTS: OldPageRedirect[] = [
  // Meeting documents are a result type of Search (`types=meeting_documents`); the old page took `search=`.
  // Search is a section of the National page (#5277): an old search link keeps its words and filters and lands on it.
  { from: '/search', to: '/stories', hash: 'search' },
  { from: '/documents', to: '/stories', params: { types: 'meeting_documents' }, rename: { search: 'q' }, hash: 'search' },
  // Get help here lives on the place page, which needs a place id; with no id the nearest page is Explore's Find help section.
  { from: '/services', to: '/explore', hash: EXPLORE_FIND_HELP_ID },
  { from: '/nonprofits-hf', to: '/nonprofits' },
  { from: '/support', to: '/chat' },
  // Retired design experiments and the previous home page.
  { from: '/home-original', to: '/' },
  { from: '/design-lab', to: '/' },
  { from: '/design-lab/*', to: '/' },
  // Placeholder or duplicate pages: the Data Explorer holds the real numbers.
  { from: '/dashboard', to: '/data-explorer' },
  { from: '/analytics', to: '/data-explorer' },
  { from: '/heatmap', to: '/data-explorer' },
  // Advocacy opportunities came from a retired pipeline; state bills are the live action page.
  { from: '/opportunities', to: '/policy-map' },
  // No data behind these two pages: a list of outside fact-check sites and a text grader. Explore is Take action.
  { from: '/fact-checking', to: '/explore' },
  { from: '/debate-grader', to: '/explore' },
  // The feed it set up is on no page any more. Followed places, topics and email alerts are under Settings, Following.
  { from: '/feed-setup', to: '/settings', params: { section: 'account', tab: 'following' } },
]
