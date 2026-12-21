import { createPortal } from 'react-dom'
import { CalendarDays, MapPin } from 'lucide-react'
import SidesKpiRow from './SidesKpiRow'
import type { SidesKpi } from './questionReads'

/**
 * #2716 (owner, 8 Dec 2026: the meeting counts "all up top and similar"): one pair of big numbers above every home topic map,
 * national and drilled, in one style. National: the nation's meetings and the pointed-at state's. Drilled (#2665): the state's
 * and the hovered (else the page's own) county's. Every number is the map's own: a state's from the topic's state counts, a
 * county's from its places' `meetings`. A hovered place with none shows 0; one still loading shows "-", never a guess.
 * #2706: one row always, and the title takes the full width, so a long label never pushes the map down.
 */
export interface MapKpi {
  /** The meetings; null while unknown. */
  count: number | null
  /** The words under the number ("meetings nationwide", "meetings in North Carolina", "Point at a state to see its meetings"). */
  label: string
  /** #3495: nothing is pointed at, so the cell shows only its label as a hint, with no number and no dash. */
  hint?: boolean
}

export interface MapKpis {
  first: MapKpi
  second: MapKpi
  /** The whole pair as one sentence, for the title attribute and screen readers. */
  words: string
}

const fmt = (n: number | null) => (n == null ? '\u2014' : n.toLocaleString('en-US'))

/** National: the nation's meetings, and the pointed-at state's (null name: nothing is pointed at). */
export function nationalKpis(total: number | null, hoverName: string | null, hoverCount: number | null): MapKpis {
  // #3495 (owner: "278 in Iowa … x what"): the label says what the number counts.
  const second: MapKpi = hoverName
    ? { count: hoverCount, label: `meetings in ${hoverName}` }
    : { count: null, label: 'Point at a state to see its meetings', hint: true }
  const words = `${fmt(total)} meetings nationwide` + (hoverName ? `, ${fmt(hoverCount)} meetings in ${hoverName}` : '')
  return { first: { count: total, label: 'meetings nationwide' }, second, words }
}

/** Drilled: the state's meetings, and the hovered (else the page's own) county's. */
export function drilledKpis(k: { stateName: string; stateCount: number | null; countyName: string | null; countyCount: number | null }): MapKpis {
  const second: MapKpi = k.countyName
    ? { count: k.countyCount, label: `meetings in ${k.countyName}` }
    : { count: null, label: 'Point at a county to see its meetings', hint: true }
  const words = `${fmt(k.stateCount)} meetings in ${k.stateName}` + (k.countyName ? `, ${fmt(k.countyCount)} meetings in ${k.countyName}` : '')
  return { first: { count: k.stateCount, label: `meetings in ${k.stateName}` }, second, words }
}

/** #2917: the place a KPI label names: a county alone (the state is the first number), else the state. */
export function kpiPlaceName(kind: 'county' | 'state', countyName: string | null, stateName: string): string {
  return kind === 'county' && countyName ? countyName : stateName
}

/** The county's count: the sum of its placed meetings once the places are in (0 when none), "—" before. */
export function countyKpiCount(ready: boolean, countyId: string | null, byCounty: ReadonlyMap<string, number>): number | null {
  if (!ready || !countyId) return null
  return byCounty.get(countyId) ?? 0
}

/**
 * #2961 (owner: "if these are health care meetings we need to say so"): the first number's label names the topic.
 * #3481: as a phrase, "meetings on data centers in Alabama" (was "data centers meetings in Alabama").
 */
export function topicKpiLabel(subject: string, label: string): string {
  const topic = subject.trim()
  if (!topic || !/^meetings\b/.test(label)) return label
  // #3012: the home data-center map counts meetings whose records mention the words, including a server room
  // or a software contract. Say that in the label.
  if (topic === 'data centers') return label.replace(/^meetings\b/, 'meetings whose records mention data centers')
  return label.replace(/^meetings\b/, `meetings on ${topic}`)
}

/**
 * #3107 (owner, 10 Dec 2026: "the top KPIs should be on the same left panel to optimize space"): on a wide screen the pair sits
 * at the top of the home page's left panel, national and drilled alike. `column` is a three-column grid whose labels hold two
 * lines, so a hover never changes its height and the rows and the hover card under it never move. `strip` is the old row
 * above the map (the map's title for screen readers, and anywhere without a left panel).
 */
export default function MapMeetingKpis({ kpis, subject, variant = 'strip' }: { kpis: MapKpis; subject: string; variant?: 'strip' | 'column' }) {
  if (variant === 'column') {
    // #3481: a subtle icon, the number and its phrase; a cell with no number yet (nothing pointed at) shows only its hint.
    const cell = (key: string, value: number | null, label: string, Icon: typeof CalendarDays, hint = false) => (
      <span className="flex min-w-0 items-start gap-2" data-kpi={key}>
        <Icon aria-hidden="true" className="mt-1 h-4 w-4 shrink-0 text-stone-400" strokeWidth={1.75} />
        <span className="flex min-w-0 flex-col">
          {/* #3107: the number's line is kept (invisible) under a hint, so a hover never changes the panel's height. */}
          <span className={`text-2xl font-bold leading-none text-stone-900${hint ? ' invisible' : ''}`} data-kpi-value="" aria-hidden={hint || undefined}>{fmt(value)}</span>
          <span className={`mt-1 line-clamp-2 min-h-[2.5em] text-sm font-normal leading-tight ${hint ? 'text-stone-500' : 'text-stone-700'}`} data-kpi-label="" title={label}>{label}</span>
        </span>
      </span>
    )
    return (
      <span className="grid grid-cols-2 gap-x-4" data-map-kpis="column" title={`${kpis.words}${subject === 'data centers' ? ', whose records mention data centers' : `, where ${subject} came up`}`}>
        {cell('first', kpis.first.count, topicKpiLabel(subject, kpis.first.label), CalendarDays)}
        {cell('second', kpis.second.count, kpis.second.label, MapPin, kpis.second.hint)}
      </span>
    )
  }
  return (
    // #2706: one row always, so a long county name never pushes the map down; its label shortens instead.
    <span className="flex flex-nowrap items-end gap-x-8" data-map-kpis="" title={`${kpis.words}${subject === 'data centers' ? ', whose records mention data centers' : `, where ${subject} came up`}`}>
      <span className="inline-flex shrink-0 flex-col" data-kpi="first">
        <span className="text-3xl font-bold leading-none text-stone-900" data-kpi-value="">{fmt(kpis.first.count)}</span>
        <span className="mt-1 text-sm font-normal text-stone-700" data-kpi-label="">{topicKpiLabel(subject, kpis.first.label)}</span>
      </span>
      <span className="inline-flex min-w-0 flex-col" data-kpi="second">
        {/* #3495: a hint keeps the number's line (invisible), so the row's height holds, and shows no bare dash. */}
        <span className={`text-3xl font-bold leading-none text-stone-900${kpis.second.hint ? ' invisible' : ''}`} data-kpi-value="" aria-hidden={kpis.second.hint || undefined}>{fmt(kpis.second.count)}</span>
        <span className={`mt-1 min-w-0 truncate text-sm font-normal ${kpis.second.hint ? 'text-stone-500' : 'text-stone-700'}`} data-kpi-label="">{kpis.second.label}</span>
      </span>
    </span>
  )
}

/**
 * #3107: the pair in the home page's left panel (`kpiSlot`, above "What happens next"). The map keeps the same pair as its
 * ChartFrame title for screen readers, so this visible copy is hidden from them. No slot: nothing. #3179: the sides row
 * (`SidesKpiRow`) follows, for the same place, when the map shows one question.
 */
export function MapKpisInColumn({ slot, kpis, subject, sides = null }: { slot: HTMLElement | null | undefined; kpis: MapKpis; subject: string; sides?: SidesKpi | null }) {
  return slot
    ? createPortal(
        <>
          <div aria-hidden="true" data-map-kpis-column="">
            <MapMeetingKpis kpis={kpis} subject={subject} variant="column" />
          </div>
          {/* #3179: the meetings where the public took a side, for the same place; null (All questions, not loaded): none. */}
          <SidesKpiRow sides={sides} />
        </>,
        slot,
      )
    : null
}
