// The one sentence for a state's numbers (#1691), in its own file so the maps, the hover card and their tests share it
// without importing a component.
const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`

/**
 * One state's numbers as one sentence, the single wording for the line under both national maps, the keyboard's
 * announcement and the hover card (#1691): "Montana: 7 meetings where a data center came up; 3 spoke against · 2 spoke for.
 * The public mostly opposed in 2 meetings." Only what the maps already hold; an empty side is left out, so no zero is stated.
 * `sides` is the stance/position line (stanceLine, positionLine); `missing` says why there is none ("no side known");
 * `lean` is leanLine. No meetings → "Wyoming: no meetings found."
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
  const mention = o.subject === 'a data center' || o.subject === 'data centers'
  const head = o.meetings > 0
    ? mention
      ? `${plural(o.meetings, 'meeting', 'meetings')} whose records mention data centers`
      : `${plural(o.meetings, 'meeting', 'meetings')} where ${o.subject} came up`
    : 'no meetings found'
  // A sides line that is a sentence of its own ("In 3 meetings where the public spoke: …") follows a semicolon here.
  const sides = o.sides ? o.sides.replace(/^In /, 'in ') : null
  // `missing` ("no side known") is about speakers counted by hand; `lean` is a reading of the meeting. With a lean to
  // state, "no side known. The public mostly opposed in 1 meeting." would read as a contradiction, so the lean stands
  // alone.
  const tail = sides ? `; ${sides}` : o.missing && !o.lean ? `; ${o.missing}` : ''
  return `${o.name}: ${head}${tail}.${o.lean ? ` ${o.lean}` : ''}`
}

/**
 * The one small line a hover card opens with (#2450, owner: "we are wasting value side bar space with meeting number"):
 * "Alabama · 524 meetings". The full sentence (`stateCountsLine`) stays in the line under the map and the screens. Nothing
 * when no meeting is counted: a card can show a quote for a state the counts don't cover, and must never open with "no
 * meetings found" above a meeting's own words.
 */
export function cardCountsLine(o: StateCounts): string | null {
  return o.meetings > 0 ? `${o.name} · ${plural(o.meetings, 'meeting', 'meetings')}` : null
}
