/** Popup content for one HRSA health center (#2960): name, address, phone and website as the source has them, each
 *  escaped. A field HRSA leaves empty is left out, never filled in. */

import { safeUrl } from '../api/homelessResources'
import type { HealthCenterPoint } from '../api/healthCenters'
import { escapeHtml } from './mapPopup'

export function healthCenterPopupHtml(p: HealthCenterPoint): string {
  const place = [p.address, p.city, [p.state_code, p.zip].filter(Boolean).join(' ')].filter((x): x is string => Boolean(x && x.trim())).join(', ')
  const site = safeUrl(p.website_url)
  const phone = p.phone ? `<div><a href="tel:${escapeHtml(p.phone.replace(/[^+\d]/g, ''))}">${escapeHtml(p.phone)}</a></div>` : ''
  return (
    `<div class="health-center-popup"><div style="font-weight:700">${escapeHtml(p.name)}</div>` +
    (place ? `<div>${escapeHtml(place)}</div>` : '') +
    phone +
    (site ? `<div><a href="${escapeHtml(site)}" target="_blank" rel="noopener noreferrer">Website ↗</a></div>` : '') +
    `</div>`
  )
}
