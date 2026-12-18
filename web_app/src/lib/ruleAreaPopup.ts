/** Popup content for one area of the rental rules map (#3102): what the law allows there, its limit, and its section. */
import type { RuleArea } from '../api/rentalRules'
import { safeUrl } from '../api/homelessResources'
import { escapeHtml } from './mapPopup'

const DATE = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeZone: 'UTC' })
/** A bare ISO date as "Nov 17, 2026". */
export const shortDay = (iso: string) => DATE.format(new Date(`${iso}T00:00:00Z`))

/** The area's license cap and how many are in use; says so plainly when no count is published (#4050). */
function capHtml(a: RuleArea): string {
  if (a.license_cap == null) return ''
  const url = a.license_count_url ? safeUrl(a.license_count_url) : null
  const when = a.license_count_on ? ` (${escapeHtml(shortDay(a.license_count_on))})` : ''
  const used = a.license_count == null ? '' : `${a.license_count.toLocaleString('en-US')}${when}`
  return (
    `<div style="margin-top:4px"><strong>License cap: ${a.license_cap.toLocaleString('en-US')}</strong>${a.license_cap_scope ? ` for ${escapeHtml(a.license_cap_scope)}` : ''}.</div>` +
    (a.license_count == null ? '<div>We haven’t found a published count of the licenses issued under this cap.</div>' : `<div><strong>In use now:</strong> ${url ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${used} ↗</a>` : used}.</div>`)
  )
}

export function ruleAreaPopupHtml(a: RuleArea): string {
  const url = safeUrl(a.law_url)
  const cite = escapeHtml(a.section_cite)
  return (
    `<div class="rule-area-popup"><div style="font-weight:700">${escapeHtml(a.area_name ? `${a.area_name}${a.area_kind === 'historic_district' ? ' historic district' : ''}` : a.area_label)}</div>` +
    `<div>${escapeHtml(a.rule_text)}</div>` +
    (a.limit_text ? `<div style="margin-top:4px">${escapeHtml(a.limit_text)}</div>` : '') +
    capHtml(a) +
    `<div style="margin-top:4px">${url ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${cite} ↗</a>` : cite}</div></div>`
  )
}
