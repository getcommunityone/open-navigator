import { PLAIN_NAMES } from '../utils/plainNames'
/**
 * The main public sections, linked from every page's footer as plain `<a href>` links (#2192). Google reads site-wide
 * links like these when it picks Sitelinks. Every href is a `routes.json` route with `"sitemap": true`
 * (footerLinks.test.ts), so the footer never links a private or unknown page. Topics fold into Data stories (owner,
 * 2026-12-18, #4588): the topic list is linked from /stories, not from the footer.
 */
export const EXPLORE_LINKS: ReadonlyArray<{ label: string; href: string }> = [
  { label: 'Data stories', href: '/stories' },
  { label: 'What people are talking about', href: '/what-people-say' },
  { label: 'Meetings', href: '/meetings' },
  { label: PLAIN_NAMES.allPlaces, href: '/jurisdictions' },
  { label: 'Decisions map', href: '/decisions-map' },
  { label: PLAIN_NAMES.issues, href: '/policy-questions' },
  { label: 'Nonprofits', href: '/nonprofits' },
  { label: PLAIN_NAMES.explore, href: '/data-explorer/map/us/2024/median_household_income' },
  { label: 'Search', href: '/search' },
  { label: 'How it works', href: '/how-it-works' },
]
