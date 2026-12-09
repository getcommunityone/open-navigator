/**
 * #2665 (owner, 8 Dec 2026): above a drilled state's map, two big numbers side by side replace the one-line title: the state's
 * meetings on the topic and the hovered (else the page's own) county's meetings. Every number is the map's own: the state's
 * from the topic's state counts, the county's from its places' `meetings`. A county with none shows 0; one whose places have
 * not loaded shows "—", never a guess.
 */
export interface DrilledKpis {
  stateName: string
  /** The state's meetings; null while unknown. */
  stateCount: number | null
  /** The county's name ("Tuscaloosa County"), or null when no county is hovered or the page's own. */
  countyName: string | null
  /** The county's meetings; null while the places are loading. */
  countyCount: number | null
  /** #2712 (owner): the meetings that took a side for the area the card reads (the state, or the hovered county): the
   *  card's own headline number, moved onto this strip so every meeting count sits in one row. "—" where none is on record. */
  sided?: { value: string; label: string } | null
}

const fmt = (n: number | null) => (n == null ? '—' : n.toLocaleString('en-US'))

export function drilledKpiWords(k: DrilledKpis, subject: string): string {
  return `${fmt(k.stateCount)} meetings in ${k.stateName}, ${fmt(k.countyCount)} in ${k.countyName ?? 'the hovered county'}, where ${subject} came up`
}

/** The county's count: the sum of its placed meetings once the places are in (0 when none), "—" before. */
export function countyKpiCount(ready: boolean, countyId: string | null, byCounty: ReadonlyMap<string, number>): number | null {
  if (!ready || !countyId) return null
  return byCounty.get(countyId) ?? 0
}

export default function DrilledMeetingKpis({ kpis, subject }: { kpis: DrilledKpis; subject: string }) {
  return (
    // #2706: one row always, so a long county name never pushes the map down; its label shortens instead.
    <span className="flex flex-nowrap items-end gap-x-8" data-drilled-kpis="" title={drilledKpiWords(kpis, subject)}>
      <span className="inline-flex shrink-0 flex-col" data-kpi="state">
        <span className="text-3xl font-bold leading-none text-stone-900" data-kpi-value="">{fmt(kpis.stateCount)}</span>
        <span className="mt-1 text-sm font-normal text-stone-700" data-kpi-label="">meetings in {kpis.stateName}</span>
      </span>
      <span className="inline-flex min-w-0 flex-col" data-kpi="county">
        <span className="text-3xl font-bold leading-none text-stone-900" data-kpi-value="">{fmt(kpis.countyCount)}</span>
        <span className="mt-1 min-w-0 truncate text-sm font-normal text-stone-700" data-kpi-label="">{kpis.countyName ? `in ${kpis.countyName}` : 'in a county: point at one'}</span>
      </span>
      {kpis.sided && (
        <span className="inline-flex flex-col" data-kpi="sided">
          <span className="text-3xl font-bold leading-none text-stone-900" data-kpi-value="">{kpis.sided.value}</span>
          <span className="mt-1 text-sm font-normal text-stone-700" data-kpi-label="">{kpis.sided.label}</span>
        </span>
      )}
    </span>
  )
}
