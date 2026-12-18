/** Popup content for one care location (#2960, #3128): name, kind, address, phone and website as the source has them,
 *  each escaped. A field the source leaves empty is left out, never filled in. A hospital with a CMS emergency room
 *  figure (#3136) shows it with its period and source, after the 911 line; a hospital without one says nothing. */

import { safeUrl } from '../api/homelessResources'
import type { HealthCenterPoint } from '../api/healthCenters'
import { escapeHtml } from './mapPopup'

export const EMERGENCY_LINE = 'In an emergency, call 911. Don’t choose an ER by wait time.'
const ED_WHAT =
  'The median time patients spent in the emergency department before going home, as hospitals reported it to Medicare (CMS Care Compare, measure OP-18b). It is a past period, not a live wait.'
const CMS_URL = 'https://data.cms.gov/provider-data/topics/hospitals/timely-effective-care'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
/** "2025-01-01" → "Jan 2025"; a malformed date is left out. */
function monthYear(iso: string | null | undefined): string | null {
  const m = /^(\d{4})-(\d{2})-\d{2}$/.exec(iso ?? '')
  return m ? `${MONTHS[Number(m[2]) - 1]} ${m[1]}` : null
}

/** "Jan–Dec 2025", "Jul 2024–Jun 2025", or null when either end is missing. */
export function edPeriod(start: string | null | undefined, end: string | null | undefined): string | null {
  const a = monthYear(start)
  const b = monthYear(end)
  if (!a || !b) return null
  const [am, ay] = a.split(' ')
  const [bm, by] = b.split(' ')
  return ay === by ? `${am}–${bm} ${by}` : `${a}–${b}`
}

function edHtml(p: HealthCenterPoint): string {
  const n = p.ed_median_minutes
  const period = edPeriod(p.ed_period_start, p.ed_period_end)
  if (p.kind !== 'hospital' || n == null || !Number.isFinite(n) || n <= 0 || !period) return ''
  return (
    `<div class="care-popup__ed" style="margin-top:4px"><div style="font-weight:600">${escapeHtml(EMERGENCY_LINE)}</div>` +
    `<div>Typical ER visit: ${Math.round(n)} minutes (median, ${escapeHtml(period)}) ` +
    `<span role="img" aria-label="${escapeHtml(ED_WHAT)}" title="${escapeHtml(ED_WHAT)}">ⓘ</span></div>` +
    `<div style="font-size:12px">Source: <a href="${CMS_URL}" target="_blank" rel="noopener noreferrer">CMS Care Compare</a></div></div>`
  )
}

export function healthCenterPopupHtml(p: HealthCenterPoint): string {
  const place = [p.address, p.city, [p.state_code, p.zip].filter(Boolean).join(' ')].filter((x): x is string => Boolean(x && x.trim())).join(', ')
  const site = safeUrl(p.website_url)
  const phone = p.phone ? `<div><a href="tel:${escapeHtml(p.phone.replace(/[^+\d]/g, ''))}">${escapeHtml(p.phone)}</a></div>` : ''
  const kind = p.kind === 'hospital' ? 'Hospital' : 'Health center'
  return (
    `<div class="health-center-popup"><div style="font-weight:700">${escapeHtml(p.name)}</div>` +
    `<div style="font-size:12px;color:#57534e">${kind}</div>` +
    (place ? `<div>${escapeHtml(place)}</div>` : '') +
    phone +
    (site ? `<div><a href="${escapeHtml(site)}" target="_blank" rel="noopener noreferrer">Website ↗</a></div>` : '') +
    edHtml(p) +
    `</div>`
  )
}
