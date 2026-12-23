import { Link, useSearchParams } from 'react-router-dom'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { mapCounty } from '../../utils/mapDrill'
import { track } from '../../lib/analytics'
import MapCountyOpen from './MapCountyOpen'

/**
 * Where the map is (#2304): a clear "← United States map" button (#2393) and the state shown, and, when the map shows a place the
 * story doesn't speak for, the one way into that place's story, as a plain link. Clicking the map itself never opens it.
 * When `showBack` is false (e.g. a town/state-scoped Home page where the header already shows the National toggle, #5166),
 * the duplicate back button is omitted while keeping `MapCountyOpen` and any state story link.
 */
export default function MapDrillBar({
  stateCode,
  onCountry,
  storyHref,
  linkWords,
  county = false,
  showBack = true,
}: {
  stateCode: string
  onCountry: () => void
  storyHref: string | null
  /** Default "Read <state>'s story". */
  linkWords?: string
  /** #4254: name the county the address opens, with the way back to the state. */
  county?: boolean
  /** Show the "← United States map" button; false when the header toggle already provides it (#5166). */
  showBack?: boolean
}) {
  const [sp] = useSearchParams()
  const hasCounty = county && Boolean(mapCounty(sp, stateCode))
  if (!showBack && !storyHref && !hasCounty) return null
  const name = STATE_CODE_TO_NAME[stateCode] ?? stateCode
  return (
    <nav aria-label="Where the map is" className="map-drill-bar" data-map-drill={stateCode} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.4em 0.9em', margin: '0 0 0.5rem', fontSize: '0.9rem' }}>
      {/* #2393: the way back is a clear button, not a breadcrumb word. */}
      {showBack && (
        <button type="button" className="map-drill-back" onClick={onCountry}>
          <span aria-hidden="true">← </span>United States map
        </button>
      )}
      {county && <MapCountyOpen stateCode={stateCode} />}
      {storyHref && (
        <Link to={storyHref} className="font-semibold text-teal-800 underline" data-map-story-link="" onClick={() => track('select_content', { content_type: 'story_from_map', item_id: stateCode })}>
          {linkWords ?? `Read ${name}’s story`} <span aria-hidden="true">→</span>
        </Link>
      )}
    </nav>
  )
}
