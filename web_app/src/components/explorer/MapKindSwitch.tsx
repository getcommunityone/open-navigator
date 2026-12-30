import { MEETING_PARAM, meetingTopic } from '../../utils/meetingTopics'
import { placesMapOf } from './placesMaps'

/** The two kinds of map the map page draws: local issues (what came up in meetings, and where the places are) and Census
 *  measures (#5508). "Local issues", not "Local government": a data center is a local issue, not a government (#5631). */
export type MapKind = 'government' | 'community'

const KINDS: { kind: MapKind; label: string }[] = [
  { kind: 'government', label: 'Local issues' },
  { kind: 'community', label: 'Community data' },
]

/** Which kind of map a URL asks for. A meeting topic or a map of places is a local issue. */
export function mapKindOf(params: URLSearchParams): MapKind {
  return meetingTopic(params.get(MEETING_PARAM)) || placesMapOf(params) ? 'government' : 'community'
}

interface Props {
  kind: MapKind
  /** Called with the other kind. Pressing the kind on screen does nothing. */
  onPick: (kind: MapKind) => void
}

/** The first row of the map view, in the same place for both kinds, so a reader sees which one is on screen (#5508). */
export default function MapKindSwitch({ kind, onPick }: Props) {
  return (
    <div
      role="group"
      aria-label="What the map shows"
      data-testid="map-kind-switch"
      // An inset ring, not a border with padding: the row is exactly as tall as its buttons, so the map stays high on a
      // phone. Nothing is clipped here, so the site's keyboard focus outline shows whole around a button.
      className="flex w-full rounded-lg bg-white shadow-sm ring-1 ring-inset ring-slate-300 sm:inline-flex sm:w-auto"
    >
      {KINDS.map((k) => {
        const pressed = k.kind === kind
        return (
          <button
            key={k.kind}
            type="button"
            aria-pressed={pressed}
            data-testid={`map-kind-${k.kind}`}
            onClick={() => {
              if (!pressed) onPick(k.kind)
            }}
            // 44 px tall wherever the list beside the map is hidden (phones and tablets), 36 px beside it on a computer.
            className={`relative min-h-11 flex-1 whitespace-nowrap px-3 text-sm font-semibold transition-colors first:rounded-l-lg last:rounded-r-lg focus-visible:z-10 sm:flex-none sm:px-4 xl:min-h-9 ${
              pressed ? 'bg-teal-700 text-white' : 'text-slate-700 hover:bg-slate-100/70'
            }`}
          >
            {k.label}
          </button>
        )
      })}
    </div>
  )
}
