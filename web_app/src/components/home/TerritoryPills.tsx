import { TERRITORY_CODES } from '../../lib/usStates'
import { NOT_CHECKED } from './readingKey'

/** The places the story maps list as pills under the boxes (#1137): DC (a speck on the map) and the territories. */
export const MAP_PILL_CODES: string[] = ['DC', ...TERRITORY_CODES]

export interface TerritoryPill {
  code: string
  /** Full name, for the tooltip and the aria-label. */
  name: string
  /** Real meetings on the topic; 0 shows the pill muted and not clickable. */
  meetings: number
  /** The colour the map would give this place's boxes (same palette as the key). */
  fill: string
}

interface Props {
  pills: TerritoryPill[]
  onPick: (code: string) => void
  /** The place the page is scoped to, marked as current. */
  current?: string | null
}

/**
 * What a pill click does (#1137): nothing for a place with no meetings or the page's own place, the same as a box for a
 * place drawn on the map (DC), and otherwise open the place's story (a territory has no shape or county map here).
 */
export function pillAction(meetings: number, hasBox: boolean, isCurrentPlace: boolean): 'none' | 'box' | 'story' {
  if (meetings <= 0) return 'none'
  if (hasBox) return 'box'
  return isCurrentPlace ? 'none' : 'story'
}

/**
 * A map fill as a CSS background. The "not checked yet" hatch is an SVG pattern (`url(#…)`), which CSS can't paint, so it
 * becomes the same light base with diagonal stripes.
 */
export function swatchBackground(fill: string): string {
  if (fill === NOT_CHECKED.fill) return `repeating-linear-gradient(135deg, ${NOT_CHECKED.base} 0 2px, ${NOT_CHECKED.stripe} 2px 3px)`
  return fill
}

const fmt = (n: number) => n.toLocaleString('en-US')

/**
 * A row of pills under a story box map (#1137): each place's abbreviation beside a swatch in the colour its boxes would
 * have. A place with no meetings on the topic is muted, reads "0 meetings" and can't be clicked, so no colour is shown
 * that the data doesn't hold. One tap or click opens the place's story.
 */
export default function TerritoryPills({ pills, onPick, current = null }: Props) {
  if (pills.length === 0) return null
  return (
    <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="DC and US territories" data-territory-pills="">
      {pills.map((p) => {
        // The name starts with the letters on the pill, so a voice-control user can say what they see (WCAG 2.5.3).
        const label = `${p.code}, ${p.name}: ${p.meetings === 1 ? '1 meeting' : `${fmt(p.meetings)} meetings`}`
        const isCurrent = current === p.code
        if (p.meetings <= 0) {
          return (
            <li key={p.code} className="max-md:hidden">
              <span
                className="inline-flex min-h-[28px] items-center gap-1 rounded-full border border-stone-200 px-2.5 py-1 text-xs text-stone-500"
                title={label}
                role="img"
                aria-label={label}
                aria-disabled="true"
                data-pill={p.code}
                data-pill-empty=""
              >
                {p.code}
                <span aria-hidden="true">· 0 meetings</span>
              </span>
            </li>
          )
        }
        return (
          <li key={p.code}>
            <button
              type="button"
              className={`inline-flex min-h-[28px] items-center gap-1 rounded-full border px-2.5 py-1 text-xs text-stone-800 hover:border-teal-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-teal-700 ${isCurrent ? 'border-stone-900 font-semibold' : 'border-stone-300'}`}
              title={label}
              aria-label={label}
              aria-current={isCurrent ? 'true' : undefined}
              data-pill={p.code}
              onClick={() => onPick(p.code)}
            >
              <span aria-hidden="true" className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: swatchBackground(p.fill) }} data-pill-fill={p.fill} />
              {p.code}
            </button>
          </li>
        )
      })}
    </ul>
  )
}
