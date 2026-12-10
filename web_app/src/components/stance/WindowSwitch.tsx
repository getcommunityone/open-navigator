import { MAP_WINDOWS, mapWindowWords, type MapWindow } from './mapWindow'

/** The selected option's fill: the same slate green as the layer switch (#2245). */
const SELECTED = '#354F52'

/**
 * "Past 3 months | Past year | All time" (#3036): the period a unit-readings map counts, by the day of the meeting. The
 * pressed option is always the period the map is showing, so when an empty period widened to the next one, the switch
 * and the map's title say the same thing. Square, as the folio's other tabs are (only the layer switch is a pill).
 */
export default function WindowSwitch({
  window: shown,
  onWindow,
  empty = [],
}: {
  window: MapWindow
  onWindow: (w: MapWindow) => void
  /** Periods found to hold nothing (the one asked for, when the map widened past it): shown, but not pressable. */
  empty?: readonly MapWindow[]
}) {
  return (
    <span
      role="group"
      aria-label="Meetings from"
      data-window-switch={shown}
      style={{ display: 'inline-flex', alignItems: 'stretch', maxWidth: '100%', boxSizing: 'border-box', padding: 3, gap: 2, background: '#eef1f5', border: '1px solid #c9d1dc' }}
    >
      {MAP_WINDOWS.map((w) => {
        const on = w === shown
        // A period with nothing in it can't be picked: pressing it would only widen back to the one shown.
        const none = !on && empty.includes(w)
        return (
          <button
            key={w}
            type="button"
            aria-pressed={on}
            data-window={w}
            disabled={none}
            title={none ? `Nothing in ${mapWindowWords(w).toLowerCase().replace(/^past/, 'the past')}` : undefined}
            data-window-empty={none ? '' : undefined}
            onClick={() => onWindow(w)}
            style={{
              flex: '0 1 auto',
              minWidth: 'min-content',
              padding: '5px 12px',
              border: 0,
              background: on ? SELECTED : 'transparent',
              color: on ? '#ffffff' : none ? '#6b7280' : '#1f2937',
              fontWeight: 700,
              fontSize: '0.9rem',
              lineHeight: 1.2,
              cursor: on || none ? 'default' : 'pointer',
              textDecoration: none ? 'line-through' : undefined,
              textAlign: 'left',
            }}
          >
            {mapWindowWords(w)}
          </button>
        )
      })}
    </span>
  )
}
