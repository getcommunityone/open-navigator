// The screens of a topic story (#1224): the same screen-by-screen format as the Data Center Story, built only from the data
// a topic has. A screen with nothing on record, or whose only outcome is the clear one (all green), drops out of the
// story (no segment, not reached by Next). Those rows are listed on the story quality report, not on the Overview.
// Overview and the closing Recap always stay.

export type TopicScreenId = 'overview' | 'moving' | 'upcoming' | 'conferences' | 'nonprofits' | 'groups' | 'outcomes' | 'timeline' | 'positions' | 'bills' | 'ballot' | 'actions' | 'companies' | 'said' | 'decided' | 'next-steps' | 'recap'

export interface TopicScreen {
  id: TopicScreenId
  /** The screen's short word: the big word, the card, the progress segment's name ("3 of 7: Who spoke"). */
  eyebrow: string
}

export const TOPIC_STORY_SCREENS: TopicScreen[] = [
  { id: 'overview', eyebrow: 'Overview' },
  // Where it's moving (#2182): the places active on it in the last weeks, strongest status first. An empty window is left
  // out.
  { id: 'moving', eyebrow: "Where it's moving" },
  // What's coming up (#1302): second, because what a reader can still act on is where the story has most impact.
  // An empty scope is left out (#1509) and listed on the quality report.
  { id: 'upcoming', eyebrow: 'Coming up' },
  // Conferences (#2189): homelessness and housing conferences on a map and a list. Left out when there is none.
  { id: 'conferences', eyebrow: 'Conferences' },
  // Who's working on this (#1345): the nonprofits in the place tied to the topic. An empty scope is left out (#1509).
  { id: 'nonprofits', eyebrow: 'Nonprofits' },
  // Local groups (#2235): independent groups organizing against Flock cameras, from DeFlock's list. Only the license plate
  // reader story has it ('absent' elsewhere, with no note); left out when that list is not published.
  { id: 'groups', eyebrow: 'Local groups' },
  // What happened next (#1314): the chain from the meetings to what followed. Nothing followed, or only the clear
  // outcome, is left out (#1509).
  { id: 'outcomes', eyebrow: 'What happened' },
  { id: 'timeline', eyebrow: 'Over time' },
  { id: 'positions', eyebrow: 'Who spoke' },
  { id: 'bills', eyebrow: 'State bills' },
  // How voters decided (#2105): statewide ballot measures on the topic, a separate signal from the meetings. An empty
  // scope is left out.
  { id: 'ballot', eyebrow: 'Voters decided' },
  { id: 'actions', eyebrow: 'Votes' },
  { id: 'companies', eyebrow: 'Companies' },
  { id: 'said', eyebrow: 'What was said' },
  { id: 'decided', eyebrow: 'Decisions' },
  // What you can do (#1692): always in the story, whatever the data; it says what is missing instead of dropping.
  { id: 'next-steps', eyebrow: 'What you can do' },
  { id: 'recap', eyebrow: 'Recap' },
]

/**
 * What a screen's data is doing: `loading` and `error` keep the screen (it says so itself), `empty` and `uniform`
 * drop it with a reason for the quality report, `absent` drops it silently (the topic has no such data at all,
 * e.g. no companies list). `uniform` is all green: the only populated category is the clear outcome.
 */
export type ScreenAvailability = 'loading' | 'error' | 'ready' | 'empty' | 'uniform' | 'absent'

/** Why an empty screen is not in the story. */
const EMPTY_WHY: Record<TopicScreenId, string> = {
  overview: '',
  moving: 'where it is moving (no meeting on it in the last weeks)',
  conferences: 'conferences (none upcoming on this topic)',
  upcoming: 'what is coming up (nothing on the calendar, and no open state bill)',
  nonprofits: 'nonprofits (none tied to this topic on record)',
  groups: 'local groups (none listed)',
  outcomes: 'what happened next (nothing followed the meetings on record)',
  timeline: 'meetings over time (no meetings on record)',
  positions: "who spoke (the public's position isn't on record yet)",
  bills: 'state bills (none found in our copy of OpenStates)',
  ballot: 'statewide ballot measures (none tied to this topic in the NCSL database)',
  actions: 'votes by local bodies (none in the meetings read)',
  companies: 'companies named (none named in the meetings)',
  said: 'what was said (no quoted passages)',
  decided: 'decisions (none on record)',
  'next-steps': '',
  recap: '',
}

/** Why an all-green screen is not in the story. */
const UNIFORM_WHY: Record<TopicScreenId, string> = {
  overview: '',
  moving: '',
  upcoming: '',
  conferences: '',
  nonprofits: '',
  groups: '',
  outcomes: 'what happened next (all green: only the clear outcome is on record)',
  timeline: '',
  positions: 'who spoke (all green: every meeting read had the public for it)',
  bills: 'state bills (all green: every one on record was enacted)',
  ballot: '',
  actions: 'votes (all green: every one on record advanced it)',
  companies: '',
  said: '',
  decided: '',
  'next-steps': '',
  recap: '',
}

export interface DroppedScreen {
  id: TopicScreenId
  kind: 'missing' | 'uniform'
  why: string
}

export interface TopicScreenPlan {
  screens: TopicScreen[]
  /** The screens left out, in story order, for the quality report. */
  dropped: DroppedScreen[]
}

/** The screens a topic story shows for one place, from each screen's availability (missing = `loading`). */
export function planTopicScreens(avail: Partial<Record<TopicScreenId, ScreenAvailability>>): TopicScreenPlan {
  const screens: TopicScreen[] = []
  const dropped: TopicScreenPlan['dropped'] = []
  for (const s of TOPIC_STORY_SCREENS) {
    const a = s.id === 'overview' || s.id === 'next-steps' || s.id === 'recap' ? 'ready' : (avail[s.id] ?? 'loading')
    if (a === 'absent') continue
    if (a === 'empty' || a === 'uniform') {
      const why = a === 'uniform' ? UNIFORM_WHY[s.id] : EMPTY_WHY[s.id]
      dropped.push({ id: s.id, kind: a === 'uniform' ? 'uniform' : 'missing', why })
      continue
    }
    screens.push(s)
  }
  return { screens, dropped }
}

/** One sentence listing what was left out, for the quality report. Null when nothing was. Not shown on the story. */
export function droppedNote(dropped: TopicScreenPlan['dropped'], label: string): string | null {
  if (dropped.length === 0) return null
  const where = label === 'National' ? 'nationally' : `for ${label}`
  return `Not in this story ${where}: ${dropped.map((d) => d.why).join('; ')}.`
}
