/** Popup content for one place on the "around you" map (#5864). Every value is escaped. */
import { itemDetail, itemLink, itemName, type MyBlockItem } from '../utils/aroundYou'
import { escapeHtml } from './mapPopup'

export function aroundPopupHtml(i: MyBlockItem, /** "0.4 miles from your home" */ away?: string): string {
  const detail = itemDetail(i)
  const source = itemLink(i)
  return (
    `<div class="around-popup"><div style="font-weight:700">${escapeHtml(itemName(i))}</div>` +
    (detail ? `<div>${escapeHtml(detail)}</div>` : '') +
    (away ? `<div>${escapeHtml(away.charAt(0).toUpperCase() + away.slice(1))}</div>` : '') +
    (source ? `<a href="${escapeHtml(source.href)}" target="_blank" rel="noopener noreferrer">${source.words} ↗</a>` : '') +
    `</div>`
  )
}
