/** Popup content for one deadly road crash (#4022): the road, the city or county, the month and year, how many people
 *  died, and whether someone outside a moving vehicle was involved. Nothing else about the crash is served. A value NHTSA
 *  doesn't give is left out, never filled in. */

import type { CrashPoint } from '../api/deadlyCrashes'
import { escapeHtml } from './mapPopup'

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

/** The source writes cities in capitals: "FOREST PARK" reads "Forest Park". Its "(HISTORICAL)" tag on a place name is
 *  dropped. Any other spelling is kept. */
export function cityWords(raw: string): string {
  const name = raw.replace(/\s*\(historical\)\s*$/i, '')
  return name === name.toUpperCase() ? name.toLowerCase().replace(/(^|[\s\-/(.'`])([a-z])/g, (_, a: string, b: string) => a + b.toUpperCase()) : name
}

export function crashPlace(p: Pick<CrashPoint, 'city_name' | 'county_name' | 'state_code'>): string {
  return [p.city_name ? cityWords(p.city_name) : null, p.county_name, p.state_code].filter(Boolean).join(', ')
}

export function crashWhen(p: Pick<CrashPoint, 'month' | 'year'>): string {
  const m = p.month ? MONTHS[p.month - 1] : null
  return m ? `${m} ${p.year}` : p.year
}

export function deadlyCrashPopupHtml(p: CrashPoint): string {
  return (
    `<div class="deadly-crash-popup"><div style="font-weight:700">${p.deaths === 1 ? '1 person died' : `${p.deaths} people died`}</div>` +
    (p.road_name ? `<div>${escapeHtml(p.road_name)}</div>` : '') +
    `<div>${escapeHtml(crashPlace(p))}</div>` +
    `<div>${escapeHtml(crashWhen(p))}</div>` +
    (p.involved_nonmotorist ? `<div>Someone outside a moving vehicle, such as a person walking or biking, was involved.</div>` : '') +
    `</div>`
  )
}
