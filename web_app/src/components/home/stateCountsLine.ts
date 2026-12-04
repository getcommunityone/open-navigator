// The one sentence for a state's numbers (#1691), in its own file so the maps, the hover card and their tests share it
// without importing a component.
const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`

/**
 * One state's numbers as one sentence, the single wording for the line under both national maps, the keyboard's
 * announcement and the hover card (#1691): "Montana: 7 meetings where a data center came up; 3 spoke against · 2 spoke for.
 * The public mostly opposed in 2 meetings." Only what the maps already hold; an empty side is left out, so no zero is stated.
 * `sides` is the stance/position line (stanceLine, positionLine); `missing` says why there is none ("no stance on record");
 * `lean` is leanLine. No meetings → "Wyoming: no meetings on record."
 */
export function stateCountsLine(o: { name: string; meetings: number; subject: string; sides?: string | null; missing?: string | null; lean?: string | null }): string {
  const head = o.meetings > 0 ? `${plural(o.meetings, 'meeting', 'meetings')} where ${o.subject} came up` : 'no meetings on record'
  const tail = o.sides ? `; ${o.sides}` : o.missing ? `; ${o.missing}` : ''
  return `${o.name}: ${head}${tail}.${o.lean ? ` ${o.lean}` : ''}`
}
