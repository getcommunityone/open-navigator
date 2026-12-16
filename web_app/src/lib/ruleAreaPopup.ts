/** Popup content for one area of the rental rules map (#3102): what the law allows there, its limit, and its section. */
import type { RuleArea } from '../api/rentalRules'
import { safeUrl } from '../api/homelessResources'
import { escapeHtml } from './mapPopup'

export function ruleAreaPopupHtml(a: RuleArea): string {
  const url = safeUrl(a.law_url)
  const cite = escapeHtml(a.section_cite)
  return (
    `<div class="rule-area-popup"><div style="font-weight:700">${escapeHtml(a.area_name ? `${a.area_name}${a.area_kind === 'historic_district' ? ' historic district' : ''}` : a.area_label)}</div>` +
    `<div>${escapeHtml(a.rule_text)}</div>` +
    (a.limit_text ? `<div style="margin-top:4px">${escapeHtml(a.limit_text)}</div>` : '') +
    `<div style="margin-top:4px">${url ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${cite} ↗</a>` : cite}</div></div>`
  )
}
