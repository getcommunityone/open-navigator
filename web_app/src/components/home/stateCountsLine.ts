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
export interface StateCounts {
  name: string
  meetings: number
  subject: string
  sides?: string | null
  missing?: string | null
  lean?: string | null
}

export function stateCountsLine(o: StateCounts): string {
  const head = o.meetings > 0 ? `${plural(o.meetings, 'meeting', 'meetings')} where ${o.subject} came up` : 'no meetings on record'
  // A sides line that is a sentence of its own ("In 3 meetings where the public spoke: …") follows a semicolon here.
  const sides = o.sides ? o.sides.replace(/^In /, 'in ') : null
  // `missing` ("no stance on record") is about speakers counted by hand; `lean` is a reading of the meeting. With a lean to
  // state, "no stance on record. The public mostly opposed in 1 meeting." would read as a contradiction, so the lean stands
  // alone.
  const tail = sides ? `; ${sides}` : o.missing && !o.lean ? `; ${o.missing}` : ''
  return `${o.name}: ${head}${tail}.${o.lean ? ` ${o.lean}` : ''}`
}

/**
 * The line a hover card opens with: the state's line when it has meetings, nothing when none is counted. A card can show a
 * quote for a state the counts don't cover; it must never open with "no meetings on record" above a meeting's own words.
 */
export function cardCountsLine(o: StateCounts): string | null {
  return o.meetings > 0 ? stateCountsLine(o) : null
}
