import { createPortal } from 'react-dom'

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
  /** The words under the number ("meetings nationwide", "in North Carolina", "point at a state"). */
  label: string
}

export interface MapKpis {
  first: MapKpi
  second: MapKpi
  /** #2712: drilled only: the meetings that took a side for the area the card reads (the state, or the hovered county). */
  sided?: { value: string; label: string } | null
  /** The whole pair as one sentence, for the title attribute and screen readers. */
  words: string
}

const fmt = (n: number | null) => (n == null ? '\u2014' : n.toLocaleString('en-US'))

/** National: the nation's meetings, and the pointed-at state's (null name: nothing is pointed at). */
export function nationalKpis(total: number | null, hoverName: string | null, hoverCount: number | null): MapKpis {
  const second: MapKpi = hoverName ? { count: hoverCount, label: `in ${hoverName}` } : { count: null, label: 'point at a state' }
  return { first: { count: total, label: 'meetings nationwide' }, second, words: `${fmt(total)} meetings nationwide, ${fmt(second.count)} ${second.label}` }
}

/** Drilled: the state's meetings, and the hovered (else the page's own) county's. */
export function drilledKpis(k: { stateName: string; stateCount: number | null; countyName: string | null; countyCount: number | null; sided?: { value: string; label: string } | null }): MapKpis {
  const second: MapKpi = { count: k.countyCount, label: k.countyName ? `in ${k.countyName}` : 'in a county: point at one' }
  return { first: { count: k.stateCount, label: `meetings in ${k.stateName}` }, second, sided: k.sided ?? null, words: `${fmt(k.stateCount)} meetings in ${k.stateName}, ${fmt(k.countyCount)} in ${k.countyName ?? 'the hovered county'}` }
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

/** #2961 (owner: "if these are health care meetings we need to say so"): the first number's label names the topic. */
export function topicKpiLabel(subject: string, label: string): string {
  const topic = subject.trim()
  return topic && /^meetings\b/.test(label) ? `${topic} ${label}` : label
}

/**
 * #3107 (owner, 10 Dec 2026: "the top KPIs should be on the same left panel to optimize space"): on a wide screen the pair sits
 * at the top of the home page's left panel, national and drilled alike. `column` is a three-column grid whose labels hold two
 * lines, so a hover never changes its height and the rows and the hover card under it never move. `strip` is the old row
 * above the map (the map's title for screen readers, and anywhere without a left panel).
 */
export default function MapMeetingKpis({ kpis, subject, variant = 'strip' }: { kpis: MapKpis; subject: string; variant?: 'strip' | 'column' }) {
  if (variant === 'column') {
    const cell = (key: string, value: string, label: string) => (
      <span className="flex min-w-0 flex-col" data-kpi={key}>
        <span className="text-2xl font-bold leading-none text-stone-900" data-kpi-value="">{value}</span>
        <span className="mt-1 line-clamp-2 min-h-[2.5em] text-sm font-normal leading-tight text-stone-700" data-kpi-label="" title={label}>{label}</span>
      </span>
    )
    return (
      <span className="grid grid-cols-3 gap-x-3" data-map-kpis="column" title={`${kpis.words}, where ${subject} came up`}>
        {cell('first', fmt(kpis.first.count), topicKpiLabel(subject, kpis.first.label))}
        {cell('second', fmt(kpis.second.count), kpis.second.label)}
        {kpis.sided ? cell('sided', kpis.sided.value, kpis.sided.label) : <span aria-hidden="true" />}
      </span>
    )
  }
  return (
    // #2706: one row always, so a long county name never pushes the map down; its label shortens instead.
    <span className="flex flex-nowrap items-end gap-x-8" data-map-kpis="" title={`${kpis.words}, where ${subject} came up`}>
      <span className="inline-flex shrink-0 flex-col" data-kpi="first">
        <span className="text-3xl font-bold leading-none text-stone-900" data-kpi-value="">{fmt(kpis.first.count)}</span>
        <span className="mt-1 text-sm font-normal text-stone-700" data-kpi-label="">{topicKpiLabel(subject, kpis.first.label)}</span>
      </span>
      <span className="inline-flex min-w-0 flex-col" data-kpi="second">
        <span className="text-3xl font-bold leading-none text-stone-900" data-kpi-value="">{fmt(kpis.second.count)}</span>
        <span className="mt-1 min-w-0 truncate text-sm font-normal text-stone-700" data-kpi-label="">{kpis.second.label}</span>
      </span>
      {kpis.sided && (
        // #2917: one line like the county label, so a long place never grows the row and moves the map.
        <span className="inline-flex min-w-0 flex-col" data-kpi="sided">
          <span className="text-3xl font-bold leading-none text-stone-900" data-kpi-value="">{kpis.sided.value}</span>
          <span className="mt-1 min-w-0 overflow-hidden text-ellipsis whitespace-nowrap text-sm font-normal text-stone-700" data-kpi-label="" title={kpis.sided.label}>{kpis.sided.label}</span>
        </span>
      )}
    </span>
  )
}

/**
 * #3107: the pair in the home page's left panel (`kpiSlot`, above "What happens next"). The map keeps the same pair as its
 * ChartFrame title for screen readers, so this visible copy is hidden from them. No slot: nothing.
 */
export function MapKpisInColumn({ slot, kpis, subject }: { slot: HTMLElement | null | undefined; kpis: MapKpis; subject: string }) {
  return slot ? createPortal(<div aria-hidden="true" data-map-kpis-column=""><MapMeetingKpis kpis={kpis} subject={subject} variant="column" /></div>, slot) : null
}
