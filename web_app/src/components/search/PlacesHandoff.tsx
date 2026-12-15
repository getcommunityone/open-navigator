import { Link } from 'react-router-dom'
import { placesBrowseUrl, type PlacesBrowseParams } from '../../lib/placesBrowseUrl'

/**
 * Unified search → Places (#646): a link the person chooses, never a redirect. `banner` offers the Places browser;
 * `empty` names the query when search found no places for it. The carried q / state / levels become the Places
 * page's own filters, so its scope label matches (CLAUDE.md, scope label rule).
 */
export function PlacesHandoff({ mode, ...params }: { mode: 'banner' | 'empty' } & PlacesBrowseParams) {
  const href = placesBrowseUrl(params)
  const q = (params.q ?? '').trim()
  if (mode === 'empty') {
    return (
      <div className="mb-4 rounded-lg border border-gray-200 bg-white px-4 py-3 text-sm text-gray-700" data-places-handoff="empty">
        No places matched “{q}” in search.{' '}
        <Link to={href} className="font-medium text-primary-700 underline">
          Browse Places for “{q}” →
        </Link>
      </div>
    )
  }
  return (
    <div className="mb-4 flex justify-end text-sm" data-places-handoff="banner">
      <Link to={href} className="font-medium text-primary-700 underline">
        Browse all places →
      </Link>
    </div>
  )
}
