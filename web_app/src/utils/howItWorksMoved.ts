import { HOW_WE_USE_AI_URL } from './docsLinks'

/** The guides about our methods are one page beside the Terms, in the docs. */
const METHODS: ReadonlySet<string> = new Set(['ai', 'sources', 'counting', 'coverage', 'editorial-standards'])
const PAGES: Readonly<Record<string, string>> = { 'data-stories': '/stories', 'your-town': '/your-town', search: '/search' }

/** Where an old `/how-it-works/:guide` address opens now (#5845): a docs page or a page here; our mission for the rest. */
export function howItWorksMovedTo(guide: string): { docs: string } | { page: string } {
  return METHODS.has(guide) ? { docs: HOW_WE_USE_AI_URL } : { page: PAGES[guide] ?? '/about' }
}
