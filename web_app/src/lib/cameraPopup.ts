/** The camera card: popup content for one license plate reader camera on the camera map (#2229, #2954). Every value is
 *  the camera's own OpenStreetMap tag or its mapped place, escaped; an untagged value is said to be untagged, never
 *  filled in. A camera whose direction is mapped shows which way it faces, a small compass and a Street View link
 *  looking that way; one whose direction isn't mapped says so and its Street View link has no heading. */

import { compassSvg, facingDegreesLine, facingLine, streetViewUrl } from './cameraFacing'
import { escapeHtml } from './mapPopup'
import { CAMERA_COLOR } from '../components/stance/cameraColor'

export interface CameraPopupPin {
  /** `node/123`, `way/456`: the OpenStreetMap element. */
  id: string
  brand: string | null
  operator: string | null
  lat?: number
  lon?: number
  /** Every way it faces, degrees from north, as mapped; null when unmapped. */
  facing?: readonly number[] | null
  mount_type?: string | null
  place_name?: string | null
  county_name?: string | null
  state_code?: string | null
  /** ISO date of DeFlock's newest file that listed it. */
  last_seen?: string | null
}

/** The colour of the card's compass wedges: the camera layer's colour (#2976). */
const INK = CAMERA_COLOR

function row(label: string, value: string): string {
  return (
    `<div class="camera-popup__row" style="display:flex;gap:10px;justify-content:space-between;border-top:1px solid #e2e8f0;padding:3px 0">` +
    `<span class="camera-popup__label" style="color:#64748b">${label}</span><span style="text-align:right">${value}</span></div>`
  )
}

function where(pin: CameraPopupPin): string | null {
  const parts = [pin.place_name, pin.county_name, pin.state_code].filter((x): x is string => !!x)
  return parts.length ? escapeHtml(parts.join(', ')) : null
}

function seenDate(iso: string | null | undefined): string | null {
  if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' })
}

export function cameraPopupHtml(pin: CameraPopupPin): string {
  const brand = pin.brand ? escapeHtml(pin.brand) : 'Brand not tagged'
  const operator = pin.operator ? escapeHtml(pin.operator) : 'Operator not tagged'
  const osm = /^(node|way|relation)\/\d+$/.test(pin.id) ? `https://www.openstreetmap.org/${pin.id}` : null
  const facing = pin.facing && pin.facing.length ? pin.facing : null
  const line = facingLine(facing)
  const degrees = facingDegreesLine(facing)
  const place = where(pin)
  const seen = seenDate(pin.last_seen)
  const hasPoint = typeof pin.lat === 'number' && typeof pin.lon === 'number'
  const sv = hasPoint ? streetViewUrl(pin.lat!, pin.lon!, facing ? facing[0] : null) : null
  return (
    `<div class="camera-popup"><div class="camera-popup__title" style="font-weight:700">${brand}</div>` +
    `<div>${operator}</div>` +
    (line
      ? `<div class="camera-popup__facing" data-camera-facing="${facing!.join(',')}" style="display:flex;gap:8px;align-items:center;margin:6px 0">` +
        compassSvg(facing!, INK) +
        `<div><div style="font-weight:600">${line}</div><div style="font-size:12px;color:#64748b">${degrees}</div></div></div>`
      : `<div class="camera-popup__facing" data-camera-facing="" style="font-size:12px;color:#64748b;margin:6px 0">Direction not mapped</div>`) +
    (place ? row('Where', place) : '') +
    (pin.mount_type ? row('Mounted on', escapeHtml(pin.mount_type.replace(/_/g, ' '))) : '') +
    (seen ? row('Listed', `DeFlock file of ${seen}`) : '') +
    (place || pin.mount_type || seen ? '<div style="height:6px"></div>' : '') +
    (sv
      ? `<a class="camera-popup__street" href="${sv}" target="_blank" rel="noopener noreferrer">See it in Street View ↗</a>` +
        `<div style="font-size:11px;color:#64748b">${facing ? 'Opens Google Maps here, looking the way the camera faces. ' : ''}Imagery can be years old.</div>`
      : '') +
    (osm ? `<a href="${osm}" target="_blank" rel="noopener noreferrer">OpenStreetMap record ↗</a>` : '') +
    `</div>`
  )
}
