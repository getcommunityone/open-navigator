import { useId, useState } from 'react'
import { PHONE_MAP_PX, openStateLabel, smallStateCodes, type StateBox } from './smallStates'
import './SmallStateButtons.css'

interface Props {
  /** Every state's outline box in the map's view-box units (only states that can be opened). */
  boxes: readonly StateBox[]
  viewBoxWidth: number
  /** The width the map is drawn at, in px. Until it is measured the phone reference is used (also for static markup). */
  drawnWidthPx?: number
  nameOf: (code: string) => string
  /** Does what a tap on the state does. */
  onPick: (code: string) => void
  defaultOpen?: boolean
}

/**
 * A phone's disclosure for the states too small to tap on the map (#1690). One toggle under the map's legend, closed by
 * default; open, it lists a real `<button>` (44px tall) for each state whose drawn box is under 24px in either direction at
 * the width the map is drawn at, decided by `smallStateCodes` and never by a list. A button does what a tap on that state
 * does. Drawn only under 768px (SmallStateButtons.css).
 */
export default function SmallStateButtons({ boxes, viewBoxWidth, drawnWidthPx = PHONE_MAP_PX, nameOf, onPick, defaultOpen = false }: Props) {
  const [open, setOpen] = useState(defaultOpen)
  const listId = useId()
  const labelId = useId()
  const states = smallStateCodes(boxes, viewBoxWidth, drawnWidthPx)
    .map((code) => ({ code, name: nameOf(code) }))
    .sort((a, b) => a.name.localeCompare(b.name))
  if (states.length === 0) return null
  return (
    <div className="small-state-row">
      <button type="button" className="small-state-toggle" data-testid="small-state-toggle" aria-expanded={open} aria-controls={listId} onClick={() => setOpen((v) => !v)}>
        States that are small on this map <span aria-hidden="true">{open ? '▴' : '▾'}</span>
      </button>
      <div id={listId} className="small-state-row-body" data-testid="small-state-row" role="group" aria-labelledby={labelId} hidden={!open}>
        <p id={labelId} className="small-state-row-label">
          Small on this map
        </p>
        <ul className="small-state-row-list">
          {states.map((s) => (
            <li key={s.code}>
              <button type="button" className="small-state-button" data-small-state={s.code} aria-label={openStateLabel(s.name)} onClick={() => onPick(s.code)}>
                {s.name}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
