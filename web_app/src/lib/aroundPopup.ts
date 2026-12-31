/** Popup content for one place on the "around you" map (#5864). Every value is escaped. */
import { itemDetail, itemName, type MyBlockItem } from '../utils/aroundYou'
import { escapeHtml } from './mapPopup'

export function aroundPopupHtml(i: MyBlockItem): string {
  const detail = itemDetail(i)
  const source = i.source_url && /^https?:\/\//.test(i.source_url) ? i.source_url : null
  return (
    `<div class="around-popup"><div style="font-weight:700">${escapeHtml(itemName(i))}</div>` +
    (detail ? `<div>${escapeHtml(detail)}</div>` : '') +
    (source ? `<a href="${escapeHtml(source)}" target="_blank" rel="noopener noreferrer">See the source ↗</a>` : '') +
    `</div>`
  )
}
