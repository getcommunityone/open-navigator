import { Link } from 'react-router-dom'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { track } from '../../lib/analytics'
import MapCountyOpen from './MapCountyOpen'

/**
 * Where the map is (#2304): a clear "← United States map" button (#2393) and the state shown, and, when the map shows a place the
 * story doesn't speak for, the one way into that place's story, as a plain link. Clicking the map itself never opens it.
 * The button shows on a place-scoped Home too (#5205): the header's National half opens the national topics, not this map.
 */
export default function MapDrillBar({
  stateCode,
  onCountry,
  storyHref,
  linkWords,
  county = false,
}: {
  stateCode: string
  onCountry: () => void
  storyHref: string | null
  /** Default "Read <state>'s story". */
  linkWords?: string
  /** #4254: name the county the address opens, with the way back to the state. */
  county?: boolean
}) {
  const name = STATE_CODE_TO_NAME[stateCode] ?? stateCode
  return (
    <nav aria-label="Where the map is" className="map-drill-bar" data-map-drill={stateCode} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.4em 0.9em', margin: '0 0 0.5rem', fontSize: '0.9rem' }}>
      {/* #2393: the way back is a clear button, not a breadcrumb word. */}
      <button type="button" className="map-drill-back" onClick={onCountry}>
        <span aria-hidden="true">← </span>United States map
      </button>
      {county && <MapCountyOpen stateCode={stateCode} />}
      {storyHref && (
        <Link to={storyHref} className="font-semibold text-teal-800 underline" data-map-story-link="" onClick={() => track('select_content', { content_type: 'story_from_map', item_id: stateCode })}>
          {linkWords ?? `Read ${name}’s story`} <span aria-hidden="true">→</span>
        </Link>
      )}
    </nav>
  )
}
