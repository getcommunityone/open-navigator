// The caption picker (#1125): the one title a topic's record supports for one scope (national, state or city), shared by
// the story header on /stories/<topic>, the home story card and the home Browse Topics tiles.
//
// Rules, in order; each needs its own real counts and otherwise falls through to the next (CLAUDE.md, No Fabricated Data).
// Thresholds and the reasons for them: web_docs/docs/development/story-captions.md.
//   p. position (#1200): the place's conclusion from the AI reading (Jev) of its meetings, in the topic's own words
//      (utils/topicPositions): "[Ohio] mostly favors gun limits.", "[Place] hates [topic]." only for the "hates"
//      topics, else "[Place] is split on [topic].". Since #1234 (owner, 26 Nov 2026) the title is the conclusion only: no
//      count, no "(AI reading)", nothing appended; the count opens the basis line ("The public was against data centers
//      in 283 of 341 meetings where it spoke."). No visible copy says "AI reading"; the map legend discloses the method.
//      Needs at least HATES_MIN_MEETINGS meetings where the public spoke at the scope's level. Below that the rules below
//      run and the basis says how many meetings have a reading so far.
//   a. sentiment ("[Place] hates [topic]." or, for a topic without "hates", "[Place] mostly opposes [topic]."):
//      confident public-against meetings at volume, or (for "hates") the story's counted-speaker gate. The AI's "for"
//      and "mixed" labels are unreliable and never used here, in a count or a ratio.
//   a2/p2. wider_sentiment (#1182) / wider_position (#1200): the place's own reading is too thin, but the broader scope
//      the map colours (its state, then the country) passes (a) or (p). The title is that broader conclusion as the same
//      simple sentence ("America hates data centers.", #1234); the place's own facts open the basis ("Tuscaloosa,
//      Alabama talked about data centers in 2 meetings. …") and the subhead starts with the place.
//   b. disagreement ("[Place]\u2019s public and officials are divided on [topic]." #2135): officials sided against the public at volume, or
//      counted speakers split for and against ("The public in [Place] is divided on [topic].").
//   r. state_rising (#2464): where the topic is rising, as a share of recorded meetings (the topicsYoy rule), from both
//      years' real counts: nationally the fastest-rising state with a clear lead ("In the last year [America]'s
//      fastest-rising state on [T] is Texas: up 2.4 times on last year.", #2513), for a state its own rise ("[Ohio] is talking about [T] more and more: up
//      80% on last year.").
//   c. state_gap: the place leads the other states by meetings per 100,000 residents (Census ACS population, #2094; a state
//      needs STATE_GAP_MIN_MEETINGS and a population on record), or the places in its state by meetings; a near tie names both.
//      Conclusion first (#2464): "[America]'s most talkative state on [T] is South Dakota.", "[Ohio] talks about [T] more
//      than any other state." state_least: a state that talks about it less than any other state. A title never says
//      "population" or "per 100,000": the method is in the basis.
//   d. volume: the place's meeting count.
//   e. question: the topic's question.
// Then the recorded record checks the result (#1289, utils/stanceEvidence): a stance headline whose side is the opposite of
// the scope's recorded votes becomes "[Place]\u2019s public and its recorded votes are divided on [topic]."; and with fewer than 3 decisions with a recorded vote
// and fewer than 5 hand-counted speakers, any stance headline gives way to "Not enough recorded activity to say." (kind
// `insufficient`) with the facts in its basis.
// No caption or basis line ever states a zero ("0 spoke for"): a zero clause is left out (owner rule).
import type { TopicCaptionFacts } from '../api/topics'
import { countClauses, handCountSentence } from './clauses'
import { STORIES, storyScopeLabel, type StoryScope, type StoryTitlePart } from './dataStory'
import { belowStanceMinimum, evidenceFacts, recordedEvidence, stanceSide, voteMajoritySide, voteSide, voteSideClause } from './stanceEvidence'
import { GENERIC_POSITIONS, hasTopicPositions, positionVerdict, topicPositions, type PositionCounts, type TopicPositions } from './topicPositions'
import { topicSidesFromColour } from './propositionColor'

/**
 * Switches for caption rules (#2676). `rising` is off until topic tagging covers every transcript (#2620): the tagger
 * never scanned 2025 OpenPublica or any LocalView transcripts, so last year's shares are too low and every rise is
 * inflated ("Texas: up 10.5 times"). Turn it back on once a full re-tag shows even tagging across sources and years.
 * `gap` (#2707) is off for the same reason and one more: "the most talkative state" ranked meetings per 100,000
 * residents, which ranks our coverage (we hold 7,600 South Dakota meetings) rather than the state. Places compare only
 * on the share of recorded meetings (CLAUDE.md), and shares aren't comparable until #2620.
 */
export const captionFlags = { rising: false, gap: false }

// --- thresholds (story-captions.md says why) -----------------------------------------------------------------------

/** (a) Confident public-against meetings (AI reading) before "[Place] hates [topic]." leads, by scope level. */
export const HATES_MIN_MEETINGS = { national: 50, state: 10, city: 3 } as const
/**
 * (p, lower tier) Meetings where the public spoke before a place gets its own "mostly opposes / mostly supports / is split"
 * title, below the floor above (owner 2026-11-27: "If Alabama is selected, it should say Alabama …"). Never "hates": that
 * keeps the floor above. A scope whose floor is already lower (a city) is unchanged.
 */
export const LEAN_MIN_MEETINGS = 5
/**
 * "hates" and "loves" are the strong verbs (owner decision 2026-12-03, #1711): only where the public spoke in at least
 * STRONG_MIN_MEETINGS meetings at that scope and at least STRONG_MIN_SHARE of them leaned one way. A smaller majority reads
 * "mostly opposes" / "mostly supports" (or the topic's own words). Counted speakers alone never earn them. The national
 * floor of HATES_MIN_MEETINGS (50) still applies first.
 */
export const STRONG_MIN_MEETINGS = 20
export const STRONG_MIN_SHARE = 0.7

/** True only for a majority verdict that clears both STRONG_MIN_MEETINGS and STRONG_MIN_SHARE (#1711). */
export function isStrongLean(v: { kind: string; count?: number; of?: number }): boolean {
  return v.kind === 'majority' && v.of != null && v.count != null && v.of >= STRONG_MIN_MEETINGS && v.count / v.of >= STRONG_MIN_SHARE
}

/** The sentence that says when a title uses "hates" / "loves", for the method note under a map; null for a topic without them (#1711). */
export function strongVerbNote(topicKey: string | null | undefined, who: Who = 'public'): string | null {
  const c = topicKey ? CAPTION_COPY[topicKey] : undefined
  if (!c?.hates) return null
  return `The title says "${c.hates}" or "${c.loves ?? 'loves'}" only when ${WHO[who].tookSide} in at least ${STRONG_MIN_MEETINGS} meetings, at least ${Math.round(STRONG_MIN_SHARE * 100)}% of them leaned that way, and no more recorded decisions went the other way than went that way. A smaller majority reads "mostly opposes" or "mostly supports". Where more recorded decisions went the other way, it reads "[Place]\u2019s ${who === 'all' ? 'public, officials and recorded votes' : who === 'council' ? 'officials and their recorded votes' : 'public and its recorded votes'} are divided on [topic]", naming who disagrees.`
}

/** True when the title uses the topic's strong verb ("America hates data centers.", "Texas loves data centers."). */
export function hasStrongVerb(c: Pick<Caption, 'template'>, topicKey: string): boolean {
  const copy = CAPTION_COPY[topicKey]
  const verbs = [copy?.hates, copy?.loves].filter((v): v is string => Boolean(v))
  return c.template.some((part) => typeof part === 'string' && verbs.includes(part.trim()))
}
/** (b) Meetings where officials sided against the public (AI reading) before "[Place] is divided on [topic]." leads. */
export const DISAGREEMENT_MIN_MEETINGS = 10
/** (b) Counted speakers on each side before a for/against split reads as divided. */
export const SPLIT_MIN_SPEAKERS_PER_SIDE = 10
/** (b) The smaller side's share of for + against before it counts as a split (not a lopsided stance). */
export const SPLIT_MIN_MINORITY_SHARE = 0.35
/** (c) The top state's rate per 100,000 residents over the next state's before it is named alone; below this the two are named together. */
export const STATE_GAP_MIN_RATIO = 1.25
/** (c) Meetings a state needs to be ranked (with a population on record). */
export const STATE_GAP_MIN_MEETINGS = 50
/** (c) State scope: a state ranked this high or better is named by its rank. */
export const STATE_RANK_MAX = 3
/** (c) City scope: meetings the place needs before it is ranked among its state's places. */
export const PLACE_GAP_MIN_MEETINGS = 10
/**
 * (c2, #2464) "less than any other state": at least this many states listed, every one with a population, so the claim
 * holds against every state (a state not listed has no meetings on the topic).
 */
export const LEAST_MIN_STATES = 50
/** (r, #2464) Rising: this year's share of recorded meetings at least this many times last year's (1.5 = up 50%). */
export const RISING_MIN_GROWTH = 1.5
/** (r) Rising: meetings on the topic last year before a state's rise is measured (a rise from a handful is noise). */
export const RISING_MIN_LAST_YEAR_MEETINGS = 10
/** (r) National: the fastest state's growth over the next state's before it is named the fastest. */
export const RISING_MIN_LEAD = 1.25

// --- per-topic copy ------------------------------------------------------------------------------------------------

export interface CaptionCopy {
  /** The topic blank: "short-term rentals". */
  topic: string
  /** The caption-facts slug, or null for a guide with no meeting record behind it (it always shows its question). */
  facts: string | null
  /** The volume verb: "[California] took up [short-term rentals] in 570 meetings." */
  verb: string
  /** The topic as a story's name on its Start button: "Start the [data center] story". */
  story: string
  /** The pronoun for the topic in a clause after the title ("brought [them] up"). */
  pronoun: 'them' | 'it'
  /**
   * The (a) verb "hates", only for data centers, Flock and license plate readers, and pickleball, where a public against
   * is against the thing. Every other topic says `against` instead (#1182).
   */
  hates?: string
  /** The mirror of `hates` for a strong lean the other way (#1711); set on the same topics, same thresholds. */
  loves?: string
  /**
   * For a topic without "hates" (#1190): what "the public mostly opposed" takes in its (a) title and basis lines, usually
   * the topic ([T]); for gun control, where opposing could mean opposing guns or opposing gun limits (#1126, #1237),
   * "local gun-control measures". Absent (and no `hates`): (a) is skipped.
   */
  opposed?: StoryTitlePart[]
  /** (b) basis wording after "officials", when officials sided against the public, around the topic. */
  officials: { before: string; after: string }
  /** The question (e), with the place and topic blanks. */
  question: StoryTitlePart[]
}

const P = { blank: 'place' } as const
const T = { blank: 'topic' } as const
const askMeetings: StoryTitlePart[] = ['What did local meetings in ', P, ' say about ', T, '?']
const sidedAgainst = { before: 'sided against the public on ', after: '' }

export const CAPTION_COPY: Record<string, CaptionCopy> = {
  'data-centers': {
    topic: 'data centers',
    story: 'data center',
    pronoun: 'them',
    facts: 'data-centers',
    verb: 'talked about',
    hates: 'hates',
    loves: 'loves',
    officials: { before: 'backed ', after: ' while the public pushed back' },
    question: askMeetings,
  },
  'short-term-rentals': {
    topic: 'short-term rentals',
    story: 'short-term rentals',
    pronoun: 'them',
    opposed: [T],
    facts: 'short-term-rentals',
    verb: 'took up',
    officials: sidedAgainst,
    question: ['Who gets to rent out a home in ', P, '? What meetings said about ', T, '.'],
  },
  flock: {
    topic: 'Flock and license plate readers',
    story: 'Flock and license plate readers',
    pronoun: 'them',
    facts: 'flock',
    verb: 'weighed',
    hates: 'hates',
    loves: 'loves',
    officials: sidedAgainst,
    question: ['Who is watching the roads in ', P, '? What meetings said about ', T, '.'],
  },
  'license-plate-readers': {
    topic: 'Flock and license plate readers',
    story: 'Flock and license plate readers',
    pronoun: 'them',
    facts: 'license-plate-readers',
    verb: 'weighed',
    hates: 'hates',
    loves: 'loves',
    officials: sidedAgainst,
    question: askMeetings,
  },
  // Shown as "gun control" (#1237): the gun-control question is what the AI reading asks; the slug stays `guns`.
  guns: {
    topic: 'gun control',
    story: 'gun control',
    pronoun: 'it',
    opposed: ['local gun-control measures'],
    facts: 'guns',
    verb: 'took up',
    officials: sidedAgainst,
    question: askMeetings,
  },
  pickleball: {
    topic: 'pickleball',
    story: 'pickleball',
    pronoun: 'it',
    facts: 'pickleball',
    verb: 'brought up',
    hates: 'hates',
    loves: 'loves',
    officials: sidedAgainst,
    question: ['Where do the courts go in ', P, '? What meetings said about ', T, '.'],
  },
  'bike-lanes': {
    topic: 'bike lanes',
    story: 'bike lanes',
    pronoun: 'them',
    opposed: [T],
    facts: 'bike-lanes',
    verb: 'took up',
    officials: sidedAgainst,
    question: askMeetings,
  },
  'water-fluoridation': {
    topic: 'water fluoridation',
    story: 'water fluoridation',
    pronoun: 'it',
    opposed: [T],
    facts: 'water-fluoridation',
    verb: 'took up',
    officials: sidedAgainst,
    question: askMeetings,
  },
  // Guides (#1078, #1079): no meeting record backs them yet, so they always ask their question.
  'starting-a-nonprofit': {
    topic: 'a nonprofit',
    story: 'starting a nonprofit',
    pronoun: 'it',
    facts: null,
    verb: 'talked about',
    officials: sidedAgainst,
    question: ['What does it take to start ', T, ' in ', P, '?'],
  },
  insurance: {
    topic: 'insurance',
    story: 'insurance',
    pronoun: 'it',
    facts: null,
    verb: 'talked about',
    officials: sidedAgainst,
    question: ['Are you paying too much for ', T, ' in ', P, '?'],
  },
}

// --- the picker ----------------------------------------------------------------------------------------------------

export type CaptionKind =
  | 'position'
  | 'wider_position'
  | 'disagreement'
  | 'sentiment'
  | 'wider_sentiment'
  | 'state_rising'
  | 'state_gap'
  | 'state_least'
  | 'volume'
  | 'question'
  | 'insufficient'

export interface Caption {
  kind: CaptionKind
  template: StoryTitlePart[]
  /** How the place blank reads: "America", "Georgia", "Tuscaloosa, Alabama" (or the leading state(s), for a national state_gap). */
  place: string
  /** The line of real numbers under the caption; null for the question. Never states a zero. */
  basis: string | null
  /** state_rising only (#2597): the arithmetic behind the headline's number, in plain words, for the "i". */
  method?: string
  /** True when the caption rests on an AI reading of transcripts (Jev), not counted speakers: the UI labels it. */
  ai: boolean
  /** wider_sentiment / wider_position only: the broader scope the title's claim is about ("America", "Georgia"). */
  widerPlace?: string
  /** position / wider_position only (#1200): the conclusion the title states. */
  verdict?: 'against' | 'for' | 'split'
  /** True when the counts combine the public's and officials' readings (v4 `side=all`, #2085). */
  allSides?: boolean
  /** True when the counts are the voting officials' alone (v4 `side=council`, #2103). */
  council?: boolean
}

/** True when `facts.public_*` combine the public's and officials' readings (v4 `side=all`, #2085). */
export function isAllSides(facts: Pick<TopicCaptionFacts, 'side' | 'reading'> | null | undefined): boolean {
  return facts?.side === 'all' && facts.reading !== 'v1'
}

/** Whose readings `facts.public_*` count (#2103): the public (the default and every v1 topic), both, or the voting officials only. */
export type Who = 'public' | 'all' | 'council'

export function whoOf(facts: Pick<TopicCaptionFacts, 'side' | 'reading'> | null | undefined): Who {
  if (!facts || facts.reading === 'v1') return 'public'
  return facts.side === 'all' ? 'all' : facts.side === 'council' ? 'council' : 'public'
}

/** Which group a caption speaks for. */
const captionWho = (c: Pick<Caption, 'allSides' | 'council'>): Who => (c.allSides ? 'all' : c.council ? 'council' : 'public')

/** The Caption flags for a group: `allSides` (both) or `council` (voting officials only); nothing for the public. */
const whoTag = (who: Who): { allSides?: true; council?: true } => (who === 'all' ? { allSides: true } : who === 'council' ? { council: true } : {})

/** The words for each group, so a title, basis and subhead name the group whose counts they print (web_app/CLAUDE.md, scope label). */
const WHO: Record<Who, {
  actor: string; mixedActor: string; be: string; opposed: string; poss: string
  tookSide: string; whereTook: string; takingSide: string; noneFound: (topic: string) => string
  silent: (n: string) => string; noneTook: string; noneIn: string
}> = {
  public: {
    actor: 'the public', mixedActor: 'the public', be: 'was', opposed: 'the public mostly opposed', poss: "the public's",
    tookSide: 'the public spoke', whereTook: 'where it spoke', takingSide: 'the public speaking',
    noneFound: (t) => `no public comment on ${t}`,
    silent: (n) => `In ${n} the public didn't speak.`, noneTook: "the public didn't speak on", noneIn: 'the public spoke on it in none',
  },
  all: {
    actor: 'the public or officials', mixedActor: 'the public and officials', be: 'were', opposed: 'the public or officials mostly opposed', poss: "the public's or officials'",
    tookSide: 'the public or officials took a side', whereTook: 'where either took a side', takingSide: 'the public or officials taking a side',
    noneFound: (t) => `neither the public nor officials taking a side on ${t}`,
    silent: (n) => `In ${n} neither took a side.`, noneTook: 'neither the public nor officials took a side on', noneIn: 'neither the public nor officials took a side in any',
  },
  council: {
    actor: 'voting officials', mixedActor: 'voting officials', be: 'were', opposed: 'voting officials mostly opposed', poss: "voting officials'",
    tookSide: 'voting officials took a side', whereTook: 'where voting officials took a side', takingSide: 'voting officials taking a side',
    noneFound: (t) => `no voting official taking a side on ${t}`,
    silent: (n) => `In ${n} no voting official took a side.`, noneTook: 'no voting official took a side on', noneIn: 'no voting official took a side in any',
  },
}

/** The plain words for one Who (#2161): which group a surface names, so its words match the counts it prints. */
export function whoWords(who: Who): (typeof WHO)[Who] {
  return WHO[who]
}

/**
 * "Divided" always names who is divided (#2135, owner): the public against its officials, the public against the recorded
 * votes, or one group within itself. "[Place]" is the place blank (or a broader scope's name as text); a possessive on the
 * blank is folded into the control (#2240), so it reads "America\u2019s public and officials are divided on [topic]."
 */
export function dividedOfficialsTemplate(name: StoryTitlePart): StoryTitlePart[] {
  return [name, '\u2019s public and officials are divided on ', T, '.']
}

/** The group's view against the recorded votes: "[Place]\u2019s public and its recorded votes are divided on [topic]." */
export function dividedVotesTemplate(name: StoryTitlePart, who: Who = 'public'): StoryTitlePart[] {
  const group = who === 'all' ? 'public, officials and recorded votes' : who === 'council' ? 'officials and their recorded votes' : 'public and its recorded votes'
  return [name, `\u2019s ${group} are divided on `, T, '.']
}

/** One group split within itself: "The public in [Place] is divided on [topic]." */
export function dividedWithinTemplate(name: StoryTitlePart, who: Who = 'public', predicate = ' is divided on '): StoryTitlePart[] {
  const subject = who === 'all' ? 'The public and officials in ' : who === 'council' ? 'Officials in ' : 'The public in '
  return [subject, name, who === 'public' ? predicate : predicate.replace(' is divided', ' are divided'), T, '.']
}

/** "hates" -> "hate", "mostly opposes" -> "mostly oppose", "is" -> "are": the verb after a plural subject. */
function pluralVerbPhrase(phrase: string): string {
  return phrase.replace(/^(\s*(?:mostly )?)(\w+)/, (_m, lead: string, v: string) => {
    if (v === 'is') return `${lead}are`
    if (v === 'has') return `${lead}have`
    if (/(ss|us)$/.test(v) || !v.endsWith('s')) return lead + v
    if (/ies$/.test(v)) return `${lead}${v.slice(0, -3)}y`
    if (/(sses|xes|ches|shes)$/.test(v)) return lead + v.slice(0, -2)
    return lead + v.slice(0, -1)
  })
}

/**
 * A one-sided title says whose view it is when the Compare control is not the public (#2135): "[Place] mostly opposes
 * [topic]." becomes "The public and officials in [Place] mostly oppose [topic]." (All) or "Officials in [Place] \u2026" (Officials).
 * The public is the default, so its titles stay as they are (the \u24d8 under the title names the public).
 */
function nameWhoseView(c: Caption): Caption {
  const who = captionWho(c)
  if (who === 'public' || !(['position', 'sentiment', 'wider_position', 'wider_sentiment'] as string[]).includes(c.kind)) return c
  const [name, verb, ...rest] = c.template
  if (name === undefined || typeof verb !== 'string' || !verb.startsWith(' ')) return c
  if (typeof name === 'string' && name.startsWith('The ')) return c
  const subject = who === 'all' ? 'The public and officials in ' : 'Officials in '
  return { ...c, template: [subject, name, pluralVerbPhrase(verb), ...rest] }
}

/**
 * The majority clause for a topic story's Positions headline (#2085): keeps singular "the public mostly was against …"
 * when `allSides` is false, and plural "the public and officials were mostly against …" / "mostly favored …" when true.
 */
export function positionsMajorityClause(verb: string, topic: string, who: Who | boolean = 'public'): string {
  const clean = verb.replace(/^mostly /, '').replace(/ it$/, ` ${topic}`)
  const w: Who = who === true ? 'all' : who === false ? 'public' : who
  if (w !== 'public') {
    const a = WHO[w].mixedActor
    return clean.startsWith('were ') ? `${a} were mostly ${clean.slice(5)}` : `${a} mostly ${clean}`
  }
  return `the public mostly ${clean.replace(/^were /, 'was ')}`
}

const fmt = (n: number) => n.toLocaleString('en-US')
const meetingsWord = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`
/** The plain words for the AI meeting reading (#1190): what Jev read in each meeting's transcript. */
const PUBLIC_OPPOSED = 'the public mostly opposed'
/** What "the public mostly opposed" takes for a topic: its own phrase, else the topic itself. */
const opposedObject = (copy: CaptionCopy): StoryTitlePart[] => copy.opposed ?? [T]
const fillTopic = (parts: StoryTitlePart[], topic: string) =>
  parts.map((p) => (typeof p === 'string' ? p : p.blank === 'topic' ? topic : '')).join('')
/** "In 283 meetings across 32 states, the public mostly opposed data centers." (no "AI reading" in visible copy, #1222: the map legend discloses it) */
const opposedBasis = (against: number, where: string, object: string, who: Who = 'public') =>
  `In ${meetingsWord(against)} ${where}, ${who === 'public' ? PUBLIC_OPPOSED : WHO[who].opposed} ${object}.`
/** The facts answer the scope asked for (never a stale scope's numbers under the new label). */
function factsMatchScope(facts: TopicCaptionFacts, scope: StoryScope): boolean {
  const want = scope.stateCode ?? null
  if ((facts.scope.state_code ?? null) !== want) return false
  const wantCity = want ? (scope.city ?? '').toLowerCase() : ''
  return (facts.scope.city ?? '').toLowerCase() === wantCity
}

type Speakers = NonNullable<TopicCaptionFacts['speakers']>

/**
 * The scope phrase of a hand count (#1134): hand counts exist in few states, so nationally they name how many ("in 4
 * states") rather than "nationwide". The sentence itself is `handCountSentence` (utils/clauses), shared with the hero points.
 */
function handCountWhere(sp: Speakers, where: string, national: boolean): string {
  const states = sp.states ?? 0
  return national ? (states > 0 ? ` in ${fmt(states)} ${states === 1 ? 'state' : 'states'}` : '') : ` ${where}`
}

/**
 * The one title the record supports for `topicKey` (a `CAPTION_COPY` key) in `scope`. `facts` is the caption-facts response
 * for exactly that scope (null while loading or when it failed): with no facts the topic asks its question. Every number in
 * the result comes from `facts`.
 */
/**
 * `words` (#2080): the wording of the question the map shows, the default one included (owner 2026-12-06: every title
 * names the question it is for or against). The topic's own words and strong verbs ("hates", "loves") describe the topic as
 * a whole, so the question's words replace them.
 */
export function pickCaption(topicKey: string, colourFacts: TopicCaptionFacts | null | undefined, scope: StoryScope, words?: TopicPositions | null): Caption {
  // #2839: an All questions answer counts by colour (teal / red); the titles below speak of the topic's own for / against.
  const facts = topicSidesFromColour(topicKey, colourFacts)
  const c = pickFromReading(topicKey, facts, scope, words ?? null)
  if (!facts || !factsMatchScope(facts, scope)) return nameWhoseView(c)
  return nameWhoseView(checkAgainstRecord(c, topicKey, facts, scope, words ?? null))
}

/** Captions that claim which way a place leans (or that it is divided): the ones the recorded activity must back. */
const STANCE_KINDS: ReadonlySet<CaptionKind> = new Set(['position', 'wider_position', 'sentiment', 'wider_sentiment', 'disagreement'])

/** The title for a scope with too little recorded activity for any stance (#1289). */
export const NOT_ENOUGH_TITLE = 'Not enough recorded activity to say.'
/** The same title with the topic as its inline control (#1313): "Not enough recorded activity on [data centers ▾] to say." */
const NOT_ENOUGH_TEMPLATE: StoryTitlePart[] = ['Not enough recorded activity on ', T, ' to say.']

/**
 * The transcript reading for a scope with too little recorded activity (#1313), naming its own source and how many meetings
 * it covers, so it never reads as contradicting the hand count: "A reading of all 71 meeting transcripts found the public
 * speaking on data centers in 8 (6 against and 2 split)." No zero is stated as a count.
 */
function readingLine(c: PositionCounts, topic: string, words: TopicPositions, who: Who = 'public'): string {
  const spoke = c.against + c.for + c.split
  const all = c.meetings != null && c.meetings <= c.read ? 'all ' : ''
  const of = `A reading of ${all}${fmt(c.read)} meeting ${c.read === 1 ? 'transcript' : 'transcripts'}`
  const sides = countClauses(
    [
      { n: c.against, text: (n) => `${fmt(n)} ${words === GENERIC_POSITIONS ? 'against' : words.against.toLowerCase().replace(/ data centers$/, '')}` },
      { n: c.for, text: (n) => `${fmt(n)} ${words === GENERIC_POSITIONS ? 'for' : words.for.toLowerCase().replace(/ data centers$/, '')}` },
      { n: c.split, text: (n) => `both sides spoke at ${fmt(n)}` },
    ],
    { leadLarger: true },
  )
  const w = WHO[who]
  const main =
    spoke > 0
      ? `${of} found ${w.takingSide} on ${topic} in ${fmt(spoke)}${sides ? ` (${sides})` : ''}.`
      : `${of} found ${w.noneFound(topic)}.`
  const unread = c.meetings != null ? c.meetings - c.read : 0
  return unread > 0 ? `${main} ${meetingsWord(unread)} not read yet.` : main
}

/**
 * #1289: the stance headline agrees with every kind of recorded evidence. Below the minimum it says there is not enough to
 * say, with the facts; a side opposite the recorded votes becomes "divided", with both in the basis.
 */
function checkAgainstRecord(c: Caption, topicKey: string, facts: TopicCaptionFacts, scope: StoryScope, words: TopicPositions | null = null): Caption {
  if (!STANCE_KINDS.has(c.kind)) return c
  const e = recordedEvidence(facts)
  const national = !scope.stateName
  const place = national ? 'America' : storyScopeLabel(scope)
  if (belowStanceMinimum(e, topicKey)) {
    const own = positionCounts(facts, facts.meetings)
    const reading = own ? readingLine(own, CAPTION_COPY[topicKey]?.topic ?? topicKey.replace(/-/g, ' '), words ?? topicPositions(topicKey), whoOf(facts)) : ''
    return { kind: 'insufficient', template: NOT_ENOUGH_TEMPLATE, place, basis: [evidenceFacts(e), reading].filter(Boolean).join(' '), ai: Boolean(reading) }
  }
  // One rule for every level (#1781, owner 2026-12-04). A title without a strong verb gives way to "divided" when two
  // thirds of the decisions with a recorded vote went the other way (#1290). A strong verb ("hates", "loves") is for a
  // record with nothing pointing the other way, so more than half is enough: the nation's 7 of 12 as a state's 1 of 1.
  const sideOf = voteSide(e) == null && hasStrongVerb(c, topicKey) ? voteMajoritySide : voteSide
  const votes = sideOf(e)
  const side = stanceSide(c)
  if (votes && side && votes !== side) {
    return {
      kind: 'disagreement',
      template: dividedVotesTemplate(P, whoOf(facts)),
      place,
      basis: [c.basis, voteSideClause(e, CAPTION_COPY[topicKey]?.topic ?? topicKey.replace(/-/g, ' '), sideOf)].filter(Boolean).join(' '),
      ai: c.ai,
    }
  }
  return c
}

/** The caption from the AI reading and counts alone (rules p to e), before the recorded record checks it. */
function pickFromReading(topicKey: string, facts: TopicCaptionFacts | null | undefined, scope: StoryScope, chosen: TopicPositions | null = null): Caption {
  const topicCopy: CaptionCopy = CAPTION_COPY[topicKey] ?? {
    topic: topicKey.replace(/-/g, ' '),
    story: topicKey.replace(/-/g, ' '),
    pronoun: 'them',
    facts: topicKey,
    verb: 'talked about',
    officials: sidedAgainst,
    question: askMeetings,
  }
  // A chosen question (#2080) drops the topic-wide strong verbs.
  const copy: CaptionCopy = chosen ? { ...topicCopy, hates: undefined, loves: undefined, opposed: undefined } : topicCopy
  const national = !scope.stateName
  const level: keyof typeof HATES_MIN_MEETINGS = national ? 'national' : scope.city ? 'city' : 'state'
  const label = storyScopeLabel(scope)
  const place = national ? 'America' : label
  const where = national ? 'nationwide' : `in ${label}`
  const question: Caption = {
    kind: 'question',
    template: copy.question,
    place: national ? 'the United States' : label,
    // #2713: even the question gets an ⓘ, saying why there is no answer yet.
    basis: `Not enough recorded meetings ${where} discuss ${copy.topic} yet to say more. ${VOLUME_FLOOR}`,
    ai: false,
  }
  if (!copy.facts || !facts || !factsMatchScope(facts, scope)) return question
  const sp = facts.speakers
  const dis = facts.disagreement_meetings ?? 0
  const words = chosen ?? topicPositions(topicKey)
  const who = whoOf(facts)
  const sideTag = whoTag(who)

  // (p) The place's conclusion from the AI reading, in the topic's words (#1200).
  const own = positionCounts(facts, facts.meetings)
  let lowerTier: Caption | null = null
  if (own) {
    const v = positionVerdict(own, HATES_MIN_MEETINGS[level])
    // The lower tier (#1224, owner 2026-11-27): from LEAN_MIN_MEETINGS meetings where the public spoke, the place's own
    // majority ("Alabama mostly opposes data centers.") or "is split", never "hates" (that keeps the floor above).
    const lower = Math.min(LEAN_MIN_MEETINGS, HATES_MIN_MEETINGS[level])
    const v2 = v.kind === 'too_few' ? positionVerdict(own, lower) : null
    if (v2 && v2.kind !== 'too_few') {
      const plain: CaptionCopy = { ...copy, hates: undefined, loves: undefined }
      lowerTier = {
        kind: 'position',
        template: positionTemplate(plain, words, v2, null, who),
        place,
        basis: `${positionClaim(plain, words, v2, null, who)} ${positionBasis(own, words, where, dis, facts.lean_meetings, copy.topic, who)}`,
        ai: true,
        verdict: v2.kind === 'majority' ? v2.side : 'split',
        ...sideTag,
      }
    }
    if (v.kind !== 'too_few') {
      const where2 = national ? 'nationwide' : `in ${label}`
      return {
        kind: 'position',
        template: positionTemplate(copy, words, v, null, who),
        place,
        // The title is the short conclusion (#1222); its count ("283 of 341 meetings where it spoke") leads the basis.
        basis: `${positionClaim(copy, words, v, null, who)} ${positionBasis(own, words, where2, dis, facts.lean_meetings, copy.topic, who)}`,
        ai: true,
        verdict: v.kind === 'majority' ? v.side : 'split',
        ...sideTag,
      }
    }
  }
  // (p2) Too few (or none) of its own: the nearest broader scope with a conclusion, named. It takes (a2)'s place, after
  // the place's own (a) and (b) (counted speakers can still give a place its own title), and only with the new counts:
  // the against-only (a2) would contradict a broader scope that is split.
  const hasPositions = 'public_split_meetings' in facts
  const widerFn = hasPositions ? () => (national ? null : widerPosition(copy, words, facts, own, label, level)) : null
  // Below the floor (or no reading): the rules below keep today's title; the line under it says how many meetings have a
  // reading so far (#1200).
  // An older API without the split and silent counts gets no note (it can't tell none from not sent).
  const readingNote = hasTopicPositions(topicKey) && hasPositions && facts.lean_meetings != null ? readingSoFar(own, facts.meetings ?? null, copy.topic, where, facts.lean_meetings, who) : null
  const withNote = (c: Caption): Caption =>
    readingNote && c.kind !== 'question' && !c.ai ? { ...c, basis: [c.basis, readingNote].filter(Boolean).join(' ') } : c
  const legacy = pickLegacy(copy, topicKey, facts, scope, { national, level, label, place, where, sp, dis, question, widerFn })
  // "Hates" on the place's own counted speakers (a) still outranks the lower tier; anything else (a broader scope's title,
  // volume) gives way to the place's own majority or split.
  if (lowerTier && legacy.kind !== 'sentiment') return lowerTier
  return withNote(legacy)
}

interface LegacyCtx {
  national: boolean
  level: keyof typeof HATES_MIN_MEETINGS
  label: string
  place: string
  where: string
  sp: TopicCaptionFacts['speakers']
  dis: number
  question: Caption
  /** (p2) when the API sends the position counts (#1200); null: the older (a2). */
  widerFn: (() => Caption | null) | null
}

/** Rules (a) to (e), unchanged since #1190: they run when the place has no conclusion from the AI reading. */
function pickLegacy(copy: CaptionCopy, topicKey: string, facts: TopicCaptionFacts, scope: StoryScope, ctx: LegacyCtx): Caption {
  const { national, level, label, place, where, sp, dis, question, widerFn } = ctx

  // (a) "[Place] hates [topic]." / "In 81 meetings, the public mostly opposed [topic]." (#1190)
  const object = opposedObject(copy)
  const stanceVerb = copy.hates ?? (copy.opposed ? 'opposed' : undefined)
  // A topic without "hates" leads with "is divided" (b) when that passes too: its "against" points one way only by the
  // question's wording (#1126), while officials and the public disagreeing needs no direction.
  const dividedFirst = !copy.hates && dis >= DISAGREEMENT_MIN_MEETINGS
  if (stanceVerb && !dividedFirst) {
    const against = facts.public_against_meetings ?? 0
    const story = STORIES[topicKey]
    const gate = story?.speakerBasis
    const total = sp ? sp.for + sp.against + sp.question + sp.neutral : 0
    const speakersPass = Boolean(
      gate && sp && gate.side === 'against' && total >= gate.minSpeakers && sp.against > 0 && sp.against >= gate.minRatio * sp.for,
    )
    const leanPasses = against >= HATES_MIN_MEETINGS[level]
    // #1711: counted speakers alone no longer earn a stance title; the meeting reading must pass.
    if (leanPasses) {
      // Nationally the basis names how many states the meetings span (#1134): "In 283 meetings across 32 states, …".
      const leanStates = facts.public_against_states ?? 0
      const leanWhere = national && leanStates > 1 ? `across ${fmt(leanStates)} states` : where
      const who = whoOf(facts)
      const lean = leanPasses ? opposedBasis(against, leanWhere, fillTopic(object, copy.topic), who) : ''
      const counted = speakersPass && sp ? (handCountSentence(sp, handCountWhere(sp, where, national)) ?? '') : ''
      return {
        kind: 'sentiment',
        // The count is in the basis (#1222): the title is the conclusion only.
        // No share to test here, so never "hates" (#1711).
        template: [P, ' mostly opposes ', ...object, '.'],
        place,
        basis: [lean, counted].filter(Boolean).join(' '),
        ai: leanPasses,
        ...whoTag(who),
      }
    }
  }

  // (b) "[Place] is divided on [topic]."
  if (dis >= DISAGREEMENT_MIN_MEETINGS) {
    const states = facts.disagreement_states ?? 0
    const span = national ? (states > 1 ? ` across ${fmt(states)} states` : '') : ` ${where}`
    return {
      kind: 'disagreement',
      template: dividedOfficialsTemplate(P),
      place,
      basis: `In ${meetingsWord(dis)}${span}, officials ${copy.officials.before}${copy.topic}${copy.officials.after}.`,
      ai: true,
    }
  }
  if (sp) {
    const lo = Math.min(sp.for, sp.against)
    const hi = Math.max(sp.for, sp.against)
    if (lo >= SPLIT_MIN_SPEAKERS_PER_SIDE && lo / (lo + hi) >= SPLIT_MIN_MINORITY_SHARE) {
      return { kind: 'disagreement', template: dividedWithinTemplate(P), place, basis: handCountSentence(sp, handCountWhere(sp, where, national)), ai: false }
    }
  }

  // (a2) The place's own reading is too thin: the nearest broader scope whose reading passes (a), named (#1182).
  // (p2) replaces it when the API sends the position counts (#1200).
  const wider = widerFn ? widerFn() : stanceVerb ? widerSentiment(copy, facts, label, level, scope.stateName ?? null) : null
  if (wider) return wider

  // (r) Where the topic is rising (#2464), compared as a share of recorded meetings. Off until #2620 (#2676).
  const rising = captionFlags.rising ? stateRising(copy, facts, scope) : null
  if (rising) return rising

  // (c) The most (or, for a state, the least) per capita. Off until places compare on shares (#2707, #2620).
  const gap = captionFlags.gap ? stateGap(copy, facts, scope) : null
  if (gap) return gap

  // (d) Plain volume.
  const m = facts.meetings ?? 0
  if (m > 0) {
    return {
      kind: 'volume',
      template: [P, ` ${copy.verb} `, T, ` in ${meetingsWord(m)}.`],
      place,
      basis: volumeBasis(copy, facts, scope, where, m),
      ai: false,
    }
  }
  // (e) The question.
  return question
}

// --- (p) position helpers (#1200) ------------------------------------------------------------------------------------

interface LeanFields {
  lean_meetings?: number | null
  public_against_meetings?: number | null
  public_for_meetings?: number | null
  public_split_meetings?: number | null
  public_silent_meetings?: number | null
}

/** The four AI-reading counts, or null when the server doesn't send split and silent (older API) or nothing is read. */
export function positionCounts(f: LeanFields | null | undefined, meetings?: number | null): PositionCounts | null {
  if (!f || f.public_split_meetings == null || f.public_silent_meetings == null) return null
  const against = f.public_against_meetings ?? 0
  const pro = f.public_for_meetings ?? 0
  // "Read" is the sum of the four, so the line under the title adds up: a reading whose label is outside the question's
  // choices (#1201) is in none of them and is not counted as read.
  const read = against + pro + f.public_split_meetings + f.public_silent_meetings
  if (read <= 0) return null
  return { meetings: meetings ?? null, read, against, for: pro, split: f.public_split_meetings, silent: f.public_silent_meetings }
}

type Verdict = Exclude<ReturnType<typeof positionVerdict>, { kind: 'too_few' }>

/**
 * The title for a conclusion (#1222, owner 2026-11-26): the short conclusion sentence only, nothing appended. `who` is the
 * place blank (the scope's own conclusion) or a broader scope's name as literal text (p2, "America hates data centers.").
 * "[California] mostly wants limits on short-term rentals." / "[America] is split on [short-term rentals]."
 */
function positionTemplate(copy: CaptionCopy, words: TopicPositions, v: Verdict, who: string | null, group: Who = 'public'): StoryTitlePart[] {
  const name: StoryTitlePart = who ?? P
  if (v.kind === 'split') {
    // #2133: with a chosen question, the split names it ("divided over plans to approve the shelter site"), not just the topic.
    const split = words.splitTitle
    if (split?.includes('{T}')) {
      const [before, after = ''] = split.split('{T}')
      const [subject, , predicate] = dividedWithinTemplate(name, group, ` ${before}`)
      return [subject, name, predicate, T, `${group === 'public' ? after : after.replace(' is divided', ' are divided')}.`]
    }
    return dividedWithinTemplate(name, group)
  }
  // #1711: the strong verbs only for a strong lean (this one place governs rules p and p2).
  if (isStrongLean(v) && v.side === 'against' && copy.hates) return [name, ` ${copy.hates} `, T, '.']
  if (isStrongLean(v) && v.side === 'for' && copy.loves) return [name, ` ${copy.loves} `, T, '.']
  const own = v.side === 'against' ? words.againstTitle : words.forTitle
  if (own) {
    // `{T}` is the topic control's place in the sentence (#1290): "[America] mostly wants [water fluoridation] ended."
    const [before, after = ''] = own.split('{T}')
    if (own.includes('{T}')) return [name, ` ${before}`, T, `${after}.`]
    // #2134: a title that names the action itself ("’s meetings mostly backed adding shelter and services") joins the place with no space.
    return [name, own.startsWith('\u2019s ') ? `${own}.` : ` ${own}.`]
  }
  return [name, v.side === 'against' ? ' mostly opposes ' : ' mostly supports ', T, '.']
}

/**
 * The conclusion with its count, for the basis line (#1222): the title states no number, so this does. `name` null: the
 * scope's own ("The public was against data centers in 283 of 341 meetings where it spoke."); a name: a broader scope's
 * ("Across America, the public was against …").
 */
function positionClaim(copy: CaptionCopy, words: TopicPositions, v: Verdict, name: string | null, who: Who = 'public'): string {
  const lead = name ? `Across ${name}, ` : ''
  const cap = (t: string) => (name ? t : t.charAt(0).toUpperCase() + t.slice(1))
  const w = WHO[who]
  if (v.kind === 'split') {
    return `${lead}${cap(`${w.mixedActor} ${w.be} mixed on `)}${copy.topic} in the ${meetingsWord(v.of)} ${w.whereTook}.`
  }
  if (v.side === 'against' && copy.hates) {
    return `${lead}${cap(`${w.actor} ${w.be} against `)}${copy.topic} in ${fmt(v.count)} of ${meetingsWord(v.of)} ${w.whereTook}.`
  }
  if (words === GENERIC_POSITIONS) {
    const side = v.side === 'against' ? 'mostly opposed' : 'mostly supported'
    return `${lead}${cap(`${w.actor} ${side} `)}${copy.topic} in ${fmt(v.count)} of ${meetingsWord(v.of)} ${w.whereTook}.`
  }
  const verb = v.side === 'against' ? words.againstVerb : words.forVerb
  return `${lead}${cap('most meetings ')}${verb}: ${fmt(v.count)} of ${fmt(v.of)} where ${w.tookSide}.`
}

/** The place's own meeting count, leading its facts when the title is a broader scope's (#1222). */
function placeCount(copy: CaptionCopy, label: string, m: number | null | undefined): string {
  // An unknown count (null) says nothing: never a made-up zero.
  if (m == null) return ''
  return m > 0 ? `${label} ${copy.verb} ${copy.topic} in ${meetingsWord(m)}.` : `${label} has no meetings on ${copy.topic} on record yet.`
}

/**
 * The line under a conclusion: every count, larger first, no zero stated (#1134). "AI reading of each meeting's transcript:
 * of 225 meetings read in California, the public spoke in 45: 30 were against the cameras, 6 for the cameras and 9 split.
 * #2965: now "The public spoke on the cameras in 45 of 225 meetings read in California: 30 against, 9 split, 6 for."
 */
/** A count's side word. A question's own words ("For: clear or close a specific encampment") are already in the title and the
 *  line above, so the counts say only "for" / "against" (#2123: the full question four times in one line was unreadable). */
function countWord(label: string, side: 'for' | 'against', plain: boolean): string {
  if (plain || /^(for|against): /i.test(label)) return side
  return label.toLowerCase()
}

function positionBasis(c: PositionCounts, words: TopicPositions, where: string, disagreement = 0, leanMeetings?: number | null, topic?: string, who: Who = 'public'): string {
  const spoke = c.against + c.for + c.split
  const sides = countClauses(
    [
      { n: c.against, text: (n) => `${fmt(n)} ${countWord(words.against, 'against', words === GENERIC_POSITIONS && who !== 'public')}` },
      { n: c.for, text: (n) => `${fmt(n)} ${countWord(words.for, 'for', words === GENERIC_POSITIONS && who !== 'public')}` },
      { n: c.split, text: (n) => `${fmt(n)} split` },
    ],
    { leadLarger: true },
  )
  // #2965 (owner: "we should not call the public it - this should be smart brevity"): one short sentence per count, the
  // group named, never "it". "The public spoke on shelters in 9 of 171 meetings read in Alabama: 8 for, 1 split."
  const on = topic ? ` on ${topic}` : ''
  const parts = [
    spoke > 0
      ? `${cap(WHO[who].tookSide)}${on} in ${fmt(spoke)} of ${meetingsWord(c.read)} read ${where}${sides ? `: ${sides}` : ''}.`
      : `${cap(WHO[who].noneTook)} ${topic ?? 'this'} in any of ${meetingsWord(c.read)} read ${where}.`,
  ]
  // Readings in labels outside the question's choices (#1204) were read, but count in none of the four.
  const lean = Math.max(c.read, leanMeetings ?? c.read)
  if (lean > c.read) parts.push(`${meetingsWord(lean - c.read)} more have a reading this page can't show yet.`)
  const unread = c.meetings != null ? c.meetings - lean : 0
  if (unread > 0) parts.push(`${fmt(unread)} of ${fmt(c.meetings!)} aren't read yet.`)
  if (disagreement > 0) parts.push(`Officials sided against the public in ${fmt(disagreement)}.`)
  return parts.join(' ')
}

const cap = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1)

/** How far the reading has got, for the line under a title that has no conclusion yet (#1200). Empty with nothing to say. */
function readingSoFar(c: PositionCounts | null, meetings: number | null, topic: string, where: string, leanMeetings: number | null, who: Who = 'public'): string {
  // Readings whose label is outside the question's choices (#1204) are counted in none of the four; say so, never hide them.
  const unusable = Math.max(0, (leanMeetings ?? 0) - (c?.read ?? 0))
  const tail = unusable > 0 ? ` ${meetingsWord(unusable)} more have a reading in labels this page can't show yet.` : ''
  if (!c) {
    return meetings && !unusable
      ? `No meeting ${where} has a reading of ${WHO[who].poss} position in these counts yet.`
      : tail.trim()
  }
  const spoke = c.against + c.for + c.split
  const of = meetings != null && meetings >= c.read ? ` of ${fmt(meetings)}` : ''
  const verb = c.read === 1 && !of ? 'has' : 'have'
  const head = `${fmt(c.read)}${of} ${c.read === 1 && !of ? 'meeting' : 'meetings'} ${verb} a reading so far`
  const w = WHO[who]
  return spoke > 0
    ? `${head}; ${w.tookSide} on ${topic} in ${fmt(spoke)}, too few for a conclusion.${tail}`
    : `${head}; in ${c.read === 1 ? 'it' : 'all of them'} ${w.noneTook} ${topic}.${tail}`
}

/**
 * (p2): the place's own reading is too thin; the first broader scope (state, then national) with a conclusion leads,
 * named, with the place's own meeting count after it.
 */
function widerPosition(
  copy: CaptionCopy,
  words: TopicPositions,
  facts: TopicCaptionFacts,
  own: PositionCounts | null,
  label: string,
  level: keyof typeof HATES_MIN_MEETINGS,
): Caption | null {
  // #1316 (owner, 27 Nov 2026): the step-up chain ends at the state; a place never borrows the country's title.
  for (const w of (facts.wider ?? []).filter((x) => x.level !== 'national')) {
    const c = positionCounts(w)
    if (!c) continue
    const v = positionVerdict(c, HATES_MIN_MEETINGS[w.level])
    if (v.kind === 'too_few') continue
    const name = w.level === 'national' ? 'America' : (w.state ?? w.state_code ?? null)
    if (!name) continue
    const m = facts.meetings
    const spoke = own ? own.against + own.for + own.split : 0
    const who = whoOf(facts)
    // The place's own reading as it is; never a zero (owner rule), and nothing when its read failed (null).
    const ownLine = !own
      ? facts.lean_meetings === 0
        ? 'None has been read yet.'
        : ''
      : spoke === 0
        ? `Of its ${meetingsWord(own.read)} read, ${WHO[who].noneIn}.`
        : `Of its ${meetingsWord(own.read)} read, ${WHO[who].tookSide} in ${fmt(spoke)}, under the ${fmt(HATES_MIN_MEETINGS[level])} a conclusion of its own needs.`
    // #1807: the broader scope's recorded votes come with it, so the town runs the same record check the scope's own page
    // does and shows exactly its title, strong verb or "is divided on" included. An older server sends no `votes` key:
    // then the check cannot be run and the title stays without a strong verb, as before.
    const hasVotes = 'votes' in w
    const e = recordedEvidence({ votes: w.votes ?? null } as TopicCaptionFacts)
    const template = positionTemplate(hasVotes ? copy : { ...copy, hates: undefined, loves: undefined }, words, v, name, who)
    const strong = template.some((part) => typeof part === 'string' && [copy.hates, copy.loves].some((verb) => verb && part.trim() === verb))
    const sideOf = voteSide(e) == null && strong ? voteMajoritySide : voteSide
    const votes = sideOf(e)
    const claim = v.kind === 'majority' ? v.side : null
    const divided = hasVotes && votes != null && claim != null && votes !== claim
    const basis = [placeCount(copy, label, m), ownLine, positionClaim(copy, words, v, name, who), positionBasis(c, words, w.level === 'national' ? 'nationwide' : `in ${name}`, 0, w.lean_meetings, copy.topic, who)]
    if (divided) basis.push(voteSideClause(e, copy.topic, sideOf))
    return {
      kind: 'wider_position',
      // The title is the broader scope's simple conclusion (#1222); the place's own facts open the basis.
      template: divided ? dividedVotesTemplate(name, who) : template,
      place: label,
      widerPlace: name,
      basis: basis.filter(Boolean).join(' '),
      ai: true,
      verdict: divided ? 'split' : v.kind === 'majority' ? v.side : 'split',
      ...whoTag(who),
    }
  }
  return null
}

/**
 * (a2): the first of the broader scopes in `facts.wider` (state, then national) whose confident public-against meetings
 * pass (a) at that scope's threshold. The title names the broader scope as literal text and keeps the place as its blank,
 * with the place's own meeting count after it.
 */
function widerSentiment(
  copy: CaptionCopy,
  facts: TopicCaptionFacts,
  label: string,
  level: keyof typeof HATES_MIN_MEETINGS,
  stateName: string | null,
): Caption | null {
  const object = opposedObject(copy)
  const who = whoOf(facts)
  const whoOpposed = who === 'public' ? 'a public mostly opposed' : WHO[who].opposed
  // What the place's own reading is, stated truly (never "too few" for a place with many readings that aren't against).
  const ownRead = facts.lean_meetings ?? 0
  const ownAgainst = facts.public_against_meetings ?? 0
  const own =
    ownRead === 0
      ? 'None has been read yet.'
      : ownAgainst === 0
        ? `Of its ${meetingsWord(ownRead)} read, none had ${whoOpposed}.`
        : `Of its ${meetingsWord(ownRead)} read, ${fmt(ownAgainst)} had ${whoOpposed}, under the ${fmt(HATES_MIN_MEETINGS[level])} a title of its own needs.`
  // #1316 (owner, 27 Nov 2026): the step-up chain ends at the state; a place never borrows the country's title.
  for (const w of (facts.wider ?? []).filter((x) => x.level !== 'national')) {
    const against = w.public_against_meetings ?? 0
    if (against < HATES_MIN_MEETINGS[w.level]) continue
    const name = w.level === 'national' ? 'America' : (w.state ?? stateName ?? w.state_code ?? null)
    if (!name) continue
    const states = w.public_against_states ?? 0
    const leanWhere = w.level === 'national' ? (states > 1 ? `across ${fmt(states)} states` : 'nationwide') : `in ${name}`
    const m = facts.meetings
    // The title is the broader scope's simple conclusion (#1222); the place's own facts open the basis.
    return {
      kind: 'wider_sentiment',
      template: [`${name} mostly opposes `, ...object, '.'],
      place: label,
      widerPlace: name,
      basis: [placeCount(copy, label, m), own, opposedBasis(against, leanWhere, fillTopic(object, copy.topic), who)].filter(Boolean).join(' '),
      ai: true,
      ...whoTag(who),
    }
  }
  return null
}

/** #2713: a topic count only grows as more transcripts are searched, so a count is a floor, never a ceiling. */
export const VOLUME_FLOOR =
  'This is a floor: some transcript collections have not been searched for topics yet, so the true number can only be higher.'
/** The fewest meetings on record, and on the topic, before a share is shown (CLAUDE.md trend floors). */
export const SHARE_MIN_RECORDED = 20
export const SHARE_MIN_TOPIC = 3

/**
 * The ⓘ behind a volume headline (#2713): how meetings were counted, this year's topic meetings out of all meetings on
 * record with the share (nation or state only, and only past the CLAUDE.md floors; a city's figures would be its
 * state's), and that the count is a floor. Every number comes from the caption facts.
 */
function volumeBasis(copy: CaptionCopy, facts: TopicCaptionFacts, scope: StoryScope, where: string, m: number): string {
  const phrases = phraseNote(facts)
  const parts = phrases
    ? [`${meetingsWord(m)} ${where} where ${copy.topic} came up.`, phrases]
    : [`${meetingsWord(m)} ${where} where ${copy.topic} came up, counted from local meeting recordings and transcripts that name it.`]
  if (!scope.city) {
    const rows = (facts.states ?? []).filter((s) => !scope.stateCode || s.state_code === scope.stateCode)
    let topic = 0
    let recorded = 0
    for (const s of rows) {
      if (s.meetings_this_year == null || s.recorded_this_year == null) continue
      topic += s.meetings_this_year
      recorded += s.recorded_this_year
    }
    const year = facts.this_year
    if (year && recorded >= SHARE_MIN_RECORDED && topic >= SHARE_MIN_TOPIC) {
      const pct = ((100 * topic) / recorded).toLocaleString('en-US', { maximumFractionDigits: 1 })
      parts.push(`In ${year} so far: ${fmt(topic)} of the ${fmt(recorded)} meetings on record ${where} (${pct}%).`)
    }
  }
  parts.push(VOLUME_FLOOR)
  return parts.join(' ')
}

const COVERAGE = 'Counted from local meeting recordings and transcripts on record; how many meetings are on record varies by state.'

/**
 * #1776: what makes a meeting count, with the topic's phrases (one hit links a transcript, int_topic_phrase): "A meeting
 * counts when its transcript uses one of these phrases: “speed limit”, “school zone” or “traffic calming”." Null when the
 * API sends no phrases (data centers, CivicSearch themes, an older API), so the sentence is never guessed.
 */
export function phraseNote(facts: Pick<TopicCaptionFacts, 'phrases'>): string | null {
  const list = (facts.phrases ?? []).map((p) => p.trim()).filter(Boolean)
  if (!list.length) return null
  const quoted = list.map((p) => `\u201c${p}\u201d`)
  const joined = quoted.length === 1 ? quoted[0] : `${quoted.slice(0, -1).join(', ')} or ${quoted[quoted.length - 1]}`
  return `A meeting counts when its transcript uses ${list.length === 1 ? 'this phrase' : 'one of these phrases'}: ${joined}.`
}

/** The coverage sentence, after the phrase sentence when there is one (#1776). */
const coverage = (facts: Pick<TopicCaptionFacts, 'phrases'>) => [phraseNote(facts), COVERAGE].filter(Boolean).join(' ')

/** A rate of meetings per 100,000 residents, one decimal ("9.4"). */
const fmtRate = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const RANKED_BY = 'Ranked by meetings per 100,000 residents:'
const RATE_BASIS = 'Rates use Census ACS population.'

const RANK_WORDS = ['', '', 'second', 'third']

function stateGap(copy: CaptionCopy, facts: TopicCaptionFacts, scope: StoryScope): Caption | null {
  // States are ranked by meetings per 100,000 residents (#2094), never by raw count: the biggest states would always lead.
  // A state needs STATE_GAP_MIN_MEETINGS and a population on record; one without a population is left out, never estimated.
  // #2464: the title is the conclusion ("Ohio talks about pickleball more than any other state."); the method (the rate
  // per 100,000 and the Census population) stays in the basis, never in the title.
  const states = facts.states
    .filter((s) => s.meetings >= STATE_GAP_MIN_MEETINGS && s.population != null && s.population > 0)
    .map((s) => ({ ...s, rate: (s.meetings / s.population!) * 100_000 }))
    .sort((a, b) => b.rate - a.rate || a.state_code.localeCompare(b.state_code))
  const name = (s: { state: string | null; state_code: string }) => s.state ?? s.state_code
  const total = facts.meetings ?? 0

  // City scope: the place against the other places in its state (place populations are not in the facts yet).
  if (scope.city && scope.stateName) {
    const places = (facts.places ?? []).filter((p) => p.meetings > 0)
    const mine = facts.place ? places.find((p) => p.name === facts.place) : undefined
    const next = places.find((p) => p !== mine)
    if (!mine || mine.meetings < PLACE_GAP_MIN_MEETINGS || !next || mine.meetings <= next.meetings) return null
    return {
      kind: 'state_gap',
      template: [P, ' talks about ', T, ` more than any other place in ${scope.stateName}.`],
      place: storyScopeLabel(scope),
      basis: `${storyScopeLabel(scope)} ${copy.verb} ${copy.topic} in ${meetingsWord(mine.meetings)}. Then ${next.name}, ${meetingsWord(next.meetings)}. ${coverage(facts)}`,
      ai: false,
    }
  }

  if (!scope.stateCode) {
    // National scope: the nation is the subject and the leading state comes second, so the headline's place blank (the
    // scope selector) reads America, never the top state (#1935, CLAUDE.md scope label rule).
    const [top, next] = states
    if (!top || !next || total <= 0) return null
    const counted = `America ${copy.verb} ${copy.topic} in ${meetingsWord(total)}.`
    if (top.rate >= STATE_GAP_MIN_RATIO * next.rate) {
      return {
        kind: 'state_gap',
        template: [P, '\u2019s most talkative state on ', T, ` is ${name(top)}.`],
        place: 'America',
        basis: `${counted} ${RANKED_BY} ${fmtRate(top.rate)} in ${name(top)}. Then ${name(next)}, ${fmtRate(next.rate)}. ${RATE_BASIS} ${coverage(facts)}`,
        ai: false,
      }
    }
    // A near tie names both, and only when they lead the third state clearly enough to be a pair.
    const third = states[2]
    if (!third || next.rate > third.rate) {
      const rates = fmtRate(top.rate) === fmtRate(next.rate) ? `${fmtRate(top.rate)} in each` : `${fmtRate(top.rate)} in ${name(top)}, ${fmtRate(next.rate)} in ${name(next)}`
      return {
        kind: 'state_gap',
        template: [P, '\u2019s most talkative states on ', T, ` are ${name(top)} and ${name(next)}.`],
        place: 'America',
        basis: `${counted} ${RANKED_BY} ${rates}. ${third ? `Then ${name(third)}, ${fmtRate(third.rate)}. ` : ''}${RATE_BASIS} ${coverage(facts)}`,
        ai: false,
      }
    }
    return null
  }

  // State scope: the state's rank among the states by rate.
  const idx = states.findIndex((s) => s.state_code === scope.stateCode)
  if (idx >= 0) {
    const mine = states[idx]!
    const counted = `${name(mine)} ${copy.verb} ${copy.topic} in ${meetingsWord(mine.meetings)}.`
    if (idx === 0) {
      const next = states[1]
      if (next && mine.rate > next.rate) {
        return {
          kind: 'state_gap',
          template: [P, ' talks about ', T, ' more than any other state.'],
          place: storyScopeLabel(scope),
          basis: `${counted} ${RANKED_BY} ${fmtRate(mine.rate)} in ${name(mine)}. Then ${name(next)}, ${fmtRate(next.rate)}. ${RATE_BASIS} ${coverage(facts)}`,
          ai: false,
        }
      }
    }
    // Ranked 2nd or 3rd, and strictly ahead of the state below (a tie has no rank to state).
    const below = states[idx + 1]
    if (idx > 0 && idx + 1 <= STATE_RANK_MAX && states[idx - 1]!.rate > mine.rate && (!below || mine.rate > below.rate)) {
      return {
        kind: 'state_gap',
        template: [P, ' talks about ', T, ` the ${RANK_WORDS[idx + 1]} most of any state.`],
        place: storyScopeLabel(scope),
        basis: `${counted} ${RANKED_BY} ${fmtRate(mine.rate)} in ${name(mine)}. Ahead: ${states.slice(0, idx).map((s) => `${name(s)} (${fmtRate(s.rate)})`).join(', ')}. ${RATE_BASIS} ${coverage(facts)}`,
        ai: false,
      }
    }
  }
  return stateLeast(copy, facts, scope)
}

/**
 * #2464 (state scope): the state talks about the topic less than any other state, by meetings per 100,000 residents. "Less
 * than any other" must hold against every state, not only the ranked ones, so it is said only when every listed state has a
 * population on record and at least LEAST_MIN_STATES are listed (a state missing from the list has no meetings on the
 * topic, so it would be lower still), and the state itself has STATE_GAP_MIN_MEETINGS (its rate is no fluke of a few).
 */
function stateLeast(copy: CaptionCopy, facts: TopicCaptionFacts, scope: StoryScope): Caption | null {
  if (!scope.stateCode || scope.city) return null
  const listed = facts.states.filter((s) => s.meetings > 0)
  if (listed.length < LEAST_MIN_STATES || listed.some((s) => s.population == null || s.population <= 0)) return null
  const ranked = listed
    .map((s) => ({ ...s, rate: (s.meetings / s.population!) * 100_000 }))
    .sort((a, b) => a.rate - b.rate || a.state_code.localeCompare(b.state_code))
  const [last, above] = ranked
  if (!last || !above || last.state_code !== scope.stateCode || last.meetings < STATE_GAP_MIN_MEETINGS || !(last.rate < above.rate)) return null
  const name = (s: { state: string | null; state_code: string }) => s.state ?? s.state_code
  return {
    kind: 'state_least',
    template: [P, ' talks about ', T, ' less than any other state.'],
    place: storyScopeLabel(scope),
    basis: `${name(last)} ${copy.verb} ${copy.topic} in ${meetingsWord(last.meetings)}. ${RANKED_BY} ${fmtRate(last.rate)} in ${name(last)}, the lowest of ${fmt(ranked.length)} states. Next lowest: ${name(above)}, ${fmtRate(above.rate)}. ${RATE_BASIS} ${coverage(facts)}`,
    ai: false,
  }
}

interface Rise {
  state_code: string
  state: string | null
  m1: number
  r1: number
  m0: number
  r0: number
  /** This year's share of recorded meetings over last year's (2.4 = up 2.4 times). */
  growth: number
}

/** A state's rise, or null without both years' real counts and the floors (#2464: no trend without both years). */
function riseOf(s: TopicCaptionFacts['states'][number]): Rise | null {
  const m1 = s.meetings_this_year
  const m0 = s.meetings_last_year
  const r1 = s.recorded_this_year
  const r0 = s.recorded_last_year
  if (m1 == null || m0 == null || r1 == null || r0 == null || r1 <= 0 || r0 <= 0) return null
  // A share over 100% is a broken join, never a value to state.
  if (m1 > r1 || m0 > r0) return null
  if (m1 < STATE_GAP_MIN_MEETINGS || m0 < RISING_MIN_LAST_YEAR_MEETINGS) return null
  return { state_code: s.state_code, state: s.state, m1, r1, m0, r0, growth: m1 / r1 / (m0 / r0) }
}

/** "up 80%", "up 2.4 times" (from twice last year's share). */
function riseLabel(g: number): string {
  if (g >= 2) return `up ${(Math.round(g * 10) / 10).toLocaleString('en-US', { maximumFractionDigits: 1 })} times`
  return `up ${Math.round((g - 1) * 100)}%`
}

const fmtShare = (m: number, r: number) => `${((m / r) * 100).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`
/** The growth as the headline states it, and its arithmetic: "…÷… = 2.4, so up 2.4 times" / "= 1.8, so up 80%". */
function riseMethod(s: Rise, y1: string, y0: string, topic: string, name: string): string {
  const g = s.growth
  const ratio = g >= 2 ? (Math.round(g * 10) / 10).toLocaleString('en-US', { maximumFractionDigits: 1 }) : (Math.round(g * 100) / 100).toFixed(2)
  return `${name}: ${topic} came up in ${fmt(s.m1)} of ${fmt(s.r1)} recorded meetings in ${y1} (${fmtShare(s.m1, s.r1)}), against ${fmt(s.m0)} of ${fmt(s.r0)} in ${y0} (${fmtShare(s.m0, s.r0)}). Dividing the first share by the second, before rounding, gives ${ratio}, so ${riseLabel(g)}. We compare shares of recorded meetings, so more recordings don't count as growth.`
}
const SHARE_NOTE = "Compared as a share of each state's recorded meetings, so more recordings don't count as growth."

/**
 * #2464: where the topic is rising, compared as a share of recorded meetings (the topicsYoy rule), so a growing recordings
 * base never fakes growth. National: the fastest-rising state, only with a clear lead over the next. State: the state's own
 * rise. City: none (the counts are the state's, and a city never borrows its state's title).
 */
function stateRising(copy: CaptionCopy, facts: TopicCaptionFacts, scope: StoryScope): Caption | null {
  if (scope.city) return null
  const y1 = facts.this_year ? `${facts.this_year} so far` : 'this year so far'
  const y0 = facts.last_year ?? 'last year'
  const name = (s: Rise) => s.state ?? s.state_code
  const detail = (s: Rise) =>
    `${name(s)}'s meetings on ${copy.topic} were ${fmtShare(s.m1, s.r1)} of its recorded meetings in ${y1} (${fmt(s.m1)} of ${fmt(s.r1)}), up from ${fmtShare(s.m0, s.r0)} in ${y0} (${fmt(s.m0)} of ${fmt(s.r0)}).`
  if (!scope.stateCode) {
    const rises = facts.states
      .map(riseOf)
      .filter((r): r is Rise => r != null)
      .sort((a, b) => b.growth - a.growth || a.state_code.localeCompare(b.state_code))
    const [top, next] = rises
    if (!top || !next || top.growth < RISING_MIN_GROWTH || top.growth < RISING_MIN_LEAD * next.growth) return null
    const then = next.growth > 1 ? `Next fastest: ${name(next)}, ${riseLabel(next.growth)}.` : ''
    return {
      kind: 'state_rising',
      // Owner, #2513: the title says the period first ("In the last year America’s ▾ fastest-rising state on …").
      template: ['In the last year ', P, '\u2019s fastest-rising state on ', T, ` is ${name(top)}: ${riseLabel(top.growth)} on last year.`],
      place: 'America',
      basis: [detail(top), then, SHARE_NOTE, coverage(facts)].filter(Boolean).join(' '),
      method: [riseMethod(top, y1, y0, copy.topic, name(top)), phraseNote(facts)].filter(Boolean).join(' '),
      ai: false,
    }
  }
  const own = facts.states.find((s) => s.state_code === scope.stateCode)
  const mine = own ? riseOf(own) : null
  if (!mine || mine.growth < RISING_MIN_GROWTH) return null
  return {
    kind: 'state_rising',
    template: [P, ' is talking about ', T, ` more and more: ${riseLabel(mine.growth)} on last year.`],
    place: storyScopeLabel(scope),
    basis: [detail(mine), SHARE_NOTE, coverage(facts)].join(' '),
    method: [riseMethod(mine, y1, y0, copy.topic, name(mine)), phraseNote(facts)].filter(Boolean).join(' '),
    ai: false,
  }
}

/** The caption as one plain sentence (for a tile, an aria-label or a test): the blanks filled in. */
/**
 * The title with the topic as its control (#1224, owner 2026-11-27: "should be able to change data centers"). A title whose
 * topic is written into its words ("Alabama mostly opposes data centers.") gets the blank on that phrase; one whose words
 * don't name it leads with it ("On [gun control]: …"); never in brackets (#1290).
 */
export function withTopicBlank(template: StoryTitlePart[], topic: string): StoryTitlePart[] {
  if (template.some((p) => typeof p !== 'string' && p.blank === 'topic')) return template
  const needle = topic.toLowerCase()
  const at = template.findIndex((p) => typeof p === 'string' && p.toLowerCase().includes(needle))
  if (at >= 0 && needle) {
    const part = template[at] as string
    const i = part.toLowerCase().indexOf(needle)
    const pieces: StoryTitlePart[] = [part.slice(0, i), T, part.slice(i + needle.length)].filter((x) => x !== '')
    return [...template.slice(0, at), ...pieces, ...template.slice(at + 1)]
  }
  // No phrase names the topic: it leads, never in brackets after the sentence (#1290, owner 2026-11-27).
  const [head, ...rest] = template
  return typeof head === 'string' ? ['On ', T, `: ${head}`, ...rest] : ['On ', T, ': ', ...template]
}

/**
 * #2740 (owner: every meeting count on one KPI strip): a plain-volume headline without its count, for a page whose KPI strip
 * already shows it ("Alabama talked about data centers in 89 meetings." → "Alabama talked about data centers."). The number
 * stays on the strip and behind the headline's i. Any other caption is returned unchanged.
 */
export function withoutHeadlineCount(caption: Caption): Caption {
  if (caption.kind !== 'volume') return caption
  const last = caption.template[caption.template.length - 1]
  if (typeof last !== 'string' || !/ in [\d,]+ meetings?\.$/.test(last)) return caption
  return { ...caption, template: [...caption.template.slice(0, -1), last.replace(/ in [\d,]+ meetings?\.$/, '.')] }
}

/**
 * #2604: the hero title shown at once, while the caption facts load. It states no claim and needs no data, only the
 * place in scope and the topic's name ("What America said about traffic safety"); the data-bearing words replace it when
 * the reading arrives. No basis, so it carries no ⓘ.
 */
export function pendingCaption(scope: StoryScope): Caption {
  return {
    kind: 'question',
    template: ['What ', P, ' said about ', T],
    place: scope.stateName ? storyScopeLabel(scope) : 'America',
    basis: null,
    ai: false,
  }
}

/** #2604: the hero caption: the neutral one while the facts are pending, else the picked (data) one. */
export function heroCaption(pending: boolean, picked: Caption, scope: StoryScope): Caption {
  return pending ? pendingCaption(scope) : picked
}

/** #2604: the hero H1's reserved height while the neutral title shows (two lines at the headline's line-height; three on a phone, #3687), so the swap doesn't jump. Never `visibility: hidden`. */
export function heroTitleStyle(pending: boolean, lines = 2): { minHeight: string } | undefined {
  return pending ? { minHeight: `${(lines * 1.08).toFixed(2)}em` } : undefined
}

export function captionText(caption: Caption, topic: string): string {
  return caption.template.map((p) => (typeof p === 'string' ? p : p.blank === 'place' ? caption.place : topic)).join('')
}

/**
 * The line under the caption (#1134), about the caption's own scope: the story's national subhead only with the national
 * "hates" caption, otherwise a sentence about the place. Null for the question. States no number (the basis does).
 */
export function captionSubhead(caption: Caption, topicKey: string, scope: StoryScope): string | null {
  const topic = CAPTION_COPY[topicKey]?.topic ?? topicKey.replace(/-/g, ' ')
  const national = !scope.stateName
  const where = national ? '' : ` in ${storyScopeLabel(scope)}`
  switch (caption.kind) {
    case 'position':
      // The national "hates" conclusion keeps the story's own subhead (data centers); otherwise a plain line on the method.
      // Only under a title that says "hates" (#1781): "mostly opposes" does not earn the story's own line.
      if (national && captionWho(caption) === 'public' && caption.verdict === 'against' && hasStrongVerb(caption, topicKey) && STORIES[topicKey]?.speakerBasis?.strongAgainstSubhead) {
        return STORIES[topicKey]!.speakerBasis!.strongAgainstSubhead
      }
      return `How ${WHO[captionWho(caption)].mixedActor} leaned on ${topic} at local meetings${where}, read from each meeting's transcript.`
    case 'wider_position':
    case 'wider_sentiment':
      // The title is the broader scope's (#1222): the line under it starts with the place in scope, which the home page
      // draws as its place control, and says why the title is the broader one. No number (the basis has them).
      // Plain words (owner, #1285): "Tuscaloosa hasn't had enough public comment on data centers to call. Showing America."
      return captionWho(caption) === 'public'
        ? `${storyScopeLabel(scope)} hasn't had enough public comment on ${topic} to call. Showing ${caption.widerPlace ?? 'the whole country'}.`
        : `${storyScopeLabel(scope)} hasn't had enough meetings where ${WHO[captionWho(caption)].tookSide} on ${topic} to call. Showing ${caption.widerPlace ?? 'the whole country'}.`
    case 'sentiment':
      // This title reads "mostly opposes" (#1711), so the story's own line, written for "hates", does not stand under it
      // (#1781).
      return `At local meetings${where || ' across the country'}, ${WHO[captionWho(caption)].actor} ${captionWho(caption) === 'public' ? 'has' : 'have'} mostly spoken against ${topic}.`
    case 'disagreement':
      return `At local meetings${where || ' across the country'}, the public and officials don't always land on the same side of ${topic}.`
    case 'insufficient':
      // Starts with the place, which the story draws as its place control (#1234). No number: the basis has them.
      return `${national ? 'The country' : storyScopeLabel(scope)} has fewer than 3 decisions with a recorded vote and fewer than 5 public speakers on ${topic}, so this page draws no conclusion about which way it leans.`
    case 'state_rising':
    case 'state_gap':
    case 'state_least':
    case 'volume':
      return `Where ${topic} came up at local meetings${where}, in the words said there.`
    default:
      return null
  }
}

/**
 * The Start button's words (#1182): it names the topic and the place in effect, "Start the data center story for Tuscaloosa,
 * Alabama". National (label "National"): no place. `fallback` names a topic with no caption copy (its subject).
 */
export function storyStartLabel(topicKey: string, label: string, fallback?: string): string {
  const raw = CAPTION_COPY[topicKey]?.story ?? fallback ?? topicKey.replace(/-/g, ' ')
  // Lowercase a plain first word ("Homelessness and shelters"), keep a name ("Flock", "ICE").
  const name = /^[A-Z][a-z]/.test(raw) && !CAPTION_COPY[topicKey] ? raw[0]!.toLowerCase() + raw.slice(1) : raw
  return `Start the ${name} story${label && label !== 'National' ? ` for ${label}` : ''}`
}

/** A title past this many characters (a long count title such as "Tuscaloosa, Alabama talked about Flock and license plate
 * readers in 12 meetings.") is set smaller, so it never runs past three lines beside the map (#1182). */
export const LONG_TITLE_CHARS = 60
export const isLongTitle = (t: string) => t.length > LONG_TITLE_CHARS
