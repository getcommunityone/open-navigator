/** Popup content for one license plate reader camera on the camera map (#2229). Every value is the camera's own
 *  OpenStreetMap tag, escaped; an untagged value is said to be untagged, never filled in. */

import { escapeHtml } from './mapPopup'

export interface CameraPopupPin {
  /** `node/123`, `way/456`: the OpenStreetMap element. */
  id: string
  brand: string | null
  operator: string | null
}

export function cameraPopupHtml(pin: CameraPopupPin): string {
  const brand = pin.brand ? escapeHtml(pin.brand) : 'Brand not tagged'
  const operator = pin.operator ? escapeHtml(pin.operator) : 'Operator not tagged'
  const osm = /^(node|way|relation)\/\d+$/.test(pin.id) ? `https://www.openstreetmap.org/${pin.id}` : null
  return (
    `<div class="camera-popup"><div style="font-weight:700">${brand}</div>` +
    `<div>${operator}</div>` +
    (osm ? `<a href="${osm}" target="_blank" rel="noopener noreferrer">OpenStreetMap record ↗</a>` : '') +
    `</div>`
  )
}
