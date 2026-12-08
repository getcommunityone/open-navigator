/** Popup content for one help listing on the "Get help here" map (#2314). Every value is escaped. */

import { type HelpResource, safeUrl } from '../api/homelessResources'
import { escapeHtml } from './mapPopup'

export function helpPopupHtml(r: HelpResource): string {
  const site = safeUrl(r.website_url)
  const phone = r.phone ? `<div><a href="tel:${escapeHtml(r.phone.replace(/[^+\d]/g, ''))}">${escapeHtml(r.phone)}</a></div>` : ''
  return (
    `<div class="help-popup"><div style="font-weight:700">${escapeHtml(r.name)}</div>` +
    (r.address ? `<div>${escapeHtml(r.address)}</div>` : '') +
    phone +
    (site ? `<a href="${escapeHtml(site)}" target="_blank" rel="noopener noreferrer">Website ↗</a>` : '') +
    `</div>`
  )
}
