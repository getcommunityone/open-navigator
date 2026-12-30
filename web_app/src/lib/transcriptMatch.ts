/**
 * Locate where a specific decision / bill was discussed inside a meeting
 * transcript, so the UI can offer a "jump to this moment" seek.
 *
 * The AI decision text is a paraphrase, not a verbatim quote, so exact substring
 * search fails. Instead we keyword-match with IDF weighting: words that are rare
 * across this transcript (a proper noun like "lambert", a code like "rsf2") carry
 * far more signal than civic boilerplate ("council", "approved", "motion"), and
 * we reward a tight cluster of distinctive words appearing together.
 */

export interface Cue {
  start: number
  text: string
}

export interface CueMatch {
  /** Seconds to seek the player to. */
  startSeconds: number
  /** Index of the first cue in the matched window. */
  cueIndex: number
  /** Distinct keywords found within the window. */
  keywords: string[]
  /** Cue indices spanned by the matched window (for transcript highlighting). */
  windowIndices: number[]
  /** IDF-weighted score (internal ranking; higher is better). */
  score: number
}

// Common English + civic-meeting boilerplate that carries little locating signal.
const STOPWORDS = new Set([
  'the', 'and', 'for', 'are', 'was', 'were', 'will', 'with', 'that', 'this',
  'from', 'have', 'has', 'had', 'not', 'but', 'all', 'any', 'can', 'her', 'his',
  'our', 'out', 'who', 'its', 'they', 'them', 'then', 'than', 'into', 'over',
  'such', 'also', 'been', 'being', 'their', 'there', 'these', 'those', 'which',
  'while', 'would', 'could', 'should', 'about', 'after', 'before', 'between',
  // civic boilerplate
  'council', 'commission', 'commissioner', 'commissioners', 'board', 'meeting',
  'motion', 'second', 'seconded', 'vote', 'voted', 'approve', 'approved',
  'approval', 'item', 'agenda', 'request', 'requested', 'requesting', 'city',
  'county', 'member', 'members', 'mayor', 'chair', 'clerk', 'staff', 'public',
  'hearing', 'order', 'roll', 'call', 'present', 'aye', 'nay', 'yes',
  // generic narrative words that collide across unrelated items (#5377)
  'brought', 'back', 'potential', 'quickly', 'continue', 'continued',
  'discussion', 'discussed', 'process', 'processed', 'further', 'future',
  'more', 'like', 'come', 'very', 'just', 'first', 'second', 'third',
  'work', 'lack', 'progress',
])

const TOKEN_RE = /[a-z0-9]+/g

/** Tokens worth matching on: content words (len>=4) plus any token with a digit. */
function meaningfulTokens(text: string): string[] {
  const raw = text.toLowerCase().match(TOKEN_RE) || []
  const out: string[] = []
  for (const t of raw) {
    if (STOPWORDS.has(t)) continue
    if (t.length < 4 && !/\d/.test(t)) continue
    out.push(t)
  }
  return out
}

/** Distinct keywords drawn from the decision's headline + statement. */
export function extractKeywords(text: string): string[] {
  return [...new Set(meaningfulTokens(text))]
}

const WINDOW_SECONDS = 30

/**
 * Tokenized cues, computed ONCE per transcript so repeated matches (one per
 * claim/badge on a page — often 15-30) don't each re-tokenize every cue. The
 * regex tokenization is the dominant cost of matching; sharing it across all
 * claims turns O(claims × cues × chars) into O(cues × chars) + cheap lookups.
 */
export interface CueIndex {
  cues: Cue[]
  /** Per-cue distinct lowercased token set (membership is O(1)). */
  tokenSets: Set<string>[]
}

/** Build the reusable token index for a transcript's cues (do this once). */
export function buildCueIndex(cues: Cue[]): CueIndex {
  const tokenSets = cues.map(
    (c) => new Set(c.text.toLowerCase().match(TOKEN_RE) || []),
  )
  return { cues, tokenSets }
}

/**
 * Find the transcript window that best matches `keywords`, or null when no
 * confident match exists. Confidence requires at least two distinct keywords
 * co-located within WINDOW_SECONDS, anchored by at least one distinctive
 * (rare-in-transcript) term — this keeps vague, generic-word-only matches from
 * surfacing a misleading "jump" button.
 */
export function findBestMatch(cues: Cue[], keywords: string[]): CueMatch | null {
  return findBestMatchIndexed(buildCueIndex(cues), keywords)
}

/**
 * Indexed variant of {@link findBestMatch}: reuses a prebuilt {@link CueIndex}
 * so the per-cue tokenization isn't repeated for every claim. Identical scoring
 * (IDF weighting, ≥2 distinct keywords, distinctive anchor, 30s window).
 */
export function findBestMatchIndexed(index: CueIndex, keywords: string[]): CueMatch | null {
  const { cues, tokenSets } = index
  if (cues.length === 0 || keywords.length === 0) return null

  const kwSet = new Set(keywords)

  // Per-cue distinct keyword hits, and document frequency (cues containing each).
  // Intersect the prebuilt per-cue token set with this claim's keywords — cheap
  // Set lookups, no re-tokenization.
  const cueHits: string[][] = []
  const docFreq = new Map<string, number>()
  for (const tokens of tokenSets) {
    const found: string[] = []
    for (const k of kwSet) {
      if (tokens.has(k)) found.push(k)
    }
    cueHits.push(found)
    for (const k of found) docFreq.set(k, (docFreq.get(k) ?? 0) + 1)
  }

  const n = cues.length
  // IDF weight: rare-in-transcript keywords dominate the score.
  const idf = (k: string) => Math.log((n + 1) / ((docFreq.get(k) ?? 0) + 1)) + 1
  // A keyword is a distinctive "anchor" if it occurs in few cues.
  const anchorThreshold = Math.max(2, Math.floor(n * 0.01))
  const isAnchor = (k: string) => (docFreq.get(k) ?? 0) > 0 && (docFreq.get(k) ?? 0) <= anchorThreshold

  let best: CueMatch | null = null

  for (let i = 0; i < n; i++) {
    if (cueHits[i].length === 0) continue // window must open on a hit

    const distinct = new Set<string>()
    const windowIndices: number[] = []
    for (
      let j = i;
      j < n && cues[j].start - cues[i].start <= WINDOW_SECONDS;
      j++
    ) {
      if (cueHits[j].length === 0) continue
      windowIndices.push(j)
      for (const k of cueHits[j]) distinct.add(k)
    }

    if (distinct.size < 2) continue
    if (![...distinct].some(isAnchor)) continue // require a distinctive anchor

    let score = 0
    for (const k of distinct) score += idf(k)

    if (!best || score > best.score) {
      best = {
        startSeconds: cues[i].start,
        cueIndex: i,
        keywords: [...distinct],
        windowIndices,
        score,
      }
    }
  }

  return best
}

/**
 * Shared confidence gate for EvidenceLink pills and MeetingPlayer's "Jump to
 * where this was discussed" button (#5377). Rejects weak 2-word / low-ratio
 * overlaps on unrelated items (e.g. "economic development department" or
 * "property owner legal") while keeping strong multi-keyword clusters on long
 * summaries and high-coverage matches on short financial items.
 */
export function isConfidentMatch(match: CueMatch | null, keywordCount: number): boolean {
  if (!match || keywordCount <= 0) return false
  const count = match.keywords.length
  if (count >= 4 && match.score >= 24) return true
  if (count >= 3 && count / keywordCount >= 0.7 && match.score >= 18) return true
  return false
}

// ---------------------------------------------------------------------------
// Where a meeting takes an item up (#5367)
// ---------------------------------------------------------------------------

export interface ItemStart {
  /** Seconds where the meeting opens the item. */
  startSeconds: number
  /** Cues from that moment on, for the quote under the player and the transcript highlight. */
  windowIndices: number[]
}

/** Words nearly every agenda item uses, so they say nothing about which item this is. */
const ITEM_STOPWORDS = new Set([
  ...STOPWORDS,
  ...(
    'under until upon within committee town township village items votes voting approves approving requests ' +
    'discussion discussed discuss decision decided following including include includes included against favor ' +
    'unanimously unanimous passed pass passes failed fails tabled table denied deny adopted adopt adopting accept ' +
    'accepted accepting authorize authorized authorizing authorizes consider considered initiated regarding allow ' +
    'allowing directed held moved move continue continued propose proposed proposal recommend recommended ' +
    'recommendation action take taken make made required require requires requirements provide provided provides ' +
    'support various specific time date next year years'
  ).split(' '),
])

/** "The next item", "item number 5", "moving on", "ordinance 2742": the words that open an item. */
const ITEM_OPENS =
  /\b(next (item|one|up|order|case|application|petition|resolution|ordinance|agenda|matter|request|on|we|is)|item (number|no|[a-z]?\d+|[a-z])\b|items? (one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen)|agenda item|(all right|okay|clerk|go to|on to)[,.]? number (\d+|one|two|three|four|five|six|seven|eight|nine|ten)|number (\d+|[a-z]+) on the agenda|on to (resolution|ordinance|item|the next)|clerk[,.]? this|mov(e|ing) (on|along|right|ahead)|moving to|(new|old|unfinished|other) business|(brings|takes|gets|moves) us|last (item|one|thing|case)|first (item|one|up|order)|second item|(resolution|ordinance|bill|case|petition|appeal|application|file) (number\b|no\b|\d+)|recommendation to|consideration (of|for|to))\b/i

/** The end of the item before it. */
const ITEM_ENDS =
  /\b(motion (carries|carried|passes|passed)|(it|that) (carries|passes)|opposed|unanimous(ly)?|ayes have it|(item|resolution|ordinance)('s| is|s)? (adopted|approved))\b/i

/** Seconds of talk that must hold the item's words. */
const ITEM_WINDOW = 45
const ITEM_OPENING_WINDOW = 75
/** Share of the item's words, weighted by how rare each is in the meeting, that must be heard together. */
const MIN_ITEM_COVER = 0.35
/** And at least this many different ones: three common words can meet by chance. */
const MIN_ITEM_WORDS = 4
/** Talk this far apart (seconds) or less is one discussion. */
const SAME_DISCUSSION = 300

function itemTokens(text: string): string[] {
  return text.toLowerCase().replace(/(\d),(?=\d{3})/g, '$1').match(TOKEN_RE) || []
}

function stem(t: string): string {
  if (/\d/.test(t)) return t
  return t.replace(/ies$/, 'y').replace(/(ments?|ings?|ed|es|s)$/, '').replace(/e$/, '')
}

/**
 * The moment a meeting takes up an item, or null when we can't be sure of it. A wrong moment is worse than none, so
 * this gives up unless all of these hold:
 *
 * 1. the item's words (headline and decision) are heard close together, weighted to the words rare in this meeting;
 * 2. no other part of the meeting fits nearly as well;
 * 3. the talk there opens an item ("next item is…") or closes the one before ("motion carries");
 * 4. the item's words were not already being used in the ten minutes before;
 * 5. no item opening in the next seven minutes fits better, as when two near-identical items follow each other.
 *
 * Checked by hand against captions: `web_docs/docs/development/decision-page-wording.md`.
 */
export function findItemStart(cues: Cue[], itemText: string): ItemStart | null {
  const keywords = itemWords(itemText)
  if (keywords.size < MIN_ITEM_WORDS || cues.length < 5) return null

  // Each time a word of the item is heard, and in how many half minutes of the meeting it is.
  const hits: { at: number; cue: number; word: string }[] = []
  const heardIn = new Map<string, Set<number>>()
  cues.forEach((c, cue) => {
    for (const word of new Set(itemTokens(c.text).map(stem))) {
      if (!keywords.has(word)) continue
      hits.push({ at: c.start, cue, word })
      if (!heardIn.has(word)) heardIn.set(word, new Set())
      heardIn.get(word)?.add(Math.floor(c.start / 30))
    }
  })
  if (hits.length === 0) return null

  const halfMinutes = Math.max(1, Math.ceil(cues[cues.length - 1].start / 30))
  const weight = (word: string) => Math.log((halfMinutes + 1) / ((heardIn.get(word)?.size ?? 0) + 1))
  let totalWeight = 0
  keywords.forEach((word) => (totalWeight += weight(word)))
  if (totalWeight <= 0) return null
  /** The item's words heard in [from, to]. */
  const heard = (from: number, to: number) => {
    const words = new Set<string>()
    for (const h of hits) {
      if (h.at > to) break
      if (h.at >= from) words.add(h.word)
    }
    return words
  }
  /** Their weighted share of all the item's words. */
  const cover = (from: number, to: number) => {
    let sum = 0
    heard(from, to).forEach((word) => (sum += weight(word)))
    return sum / totalWeight
  }

  // 1. Where the item's words are heard together.
  const windows = [...new Set(hits.map((h) => h.at))].map((at) => ({ at, cover: cover(at, at + ITEM_WINDOW) }))
  const max = Math.max(...windows.map((w) => w.cover))
  if (max < MIN_ITEM_COVER) return null
  const discussions: { from: number; to: number; cover: number }[] = []
  for (const w of windows) {
    if (w.cover < 0.6 * max) continue
    const last = discussions[discussions.length - 1]
    if (last && w.at - last.to <= SAME_DISCUSSION) {
      last.to = w.at
      last.cover = Math.max(last.cover, w.cover)
    } else discussions.push({ from: w.at, to: w.at, cover: w.cover })
  }
  const best = discussions.reduce((a, b) => (b.cover > a.cover ? b : a))

  // 2. Another part of the meeting fits nearly as well: we can't tell which one it is.
  if (discussions.some((d) => d !== best && d.cover >= 0.75 * max)) return null

  // 3. Where that item opens.
  const opens = (i: number) => ITEM_ENDS.test(cues[i].text) || ITEM_OPENS.test(`${cues[i].text} ${cues[i + 1]?.text ?? ''}`)
  const openings = cues
    .map((c, i) => ({ at: c.start, cue: i }))
    .filter((c) => c.at >= best.from - 25 && c.at <= best.from + ITEM_WINDOW && opens(c.cue))
    .map((c) => ({ ...c, ends: ITEM_ENDS.test(cues[c.cue].text), cover: cover(c.at, c.at + ITEM_OPENING_WINDOW) }))
  if (openings.length === 0) return null
  const topCover = Math.max(...openings.map((o) => o.cover))
  if (topCover < MIN_ITEM_COVER) return null
  // The first of them, unless the item before ends between it and a later one: then the first belongs to that item.
  const good = openings.filter((o) => o.cover >= 0.9 * topCover)
  let start = good[0]
  for (const o of good) if (o.ends && o.cover >= 0.97 * start.cover) start = o
  if (heard(start.at, start.at + ITEM_OPENING_WINDOW).size < MIN_ITEM_WORDS) return null

  const opening = cover(start.at, start.at + ITEM_WINDOW)
  if (opening < 0.3) return null
  // They start within the first half minute. If not, this is still the item before.
  if (cover(start.at, start.at + 30) < 0.3 * opening) return null

  // 4. The item's words were already in use before this: it is the middle of the discussion, or a later part of it.
  if (cover(start.at - 600, start.at - 20.001) > 0.35 * opening) return null

  // 5. A later item fits better: two near-identical items in a row ("2806 Short 18th Street", then 2808).
  const betterLater = cues.some(
    (c, i) =>
      c.start > start.at + 20 &&
      c.start <= start.at + 420 &&
      opens(i) &&
      cover(c.start, c.start + ITEM_WINDOW) > 1.1 * opening,
  )
  if (betterLater) return null

  const windowIndices: number[] = []
  for (let i = start.cue; i < cues.length && cues[i].start - start.at <= 15; i++) windowIndices.push(i)
  return { startSeconds: start.at, windowIndices }
}

/** How many different words of the item must be heard around a clip's start for it to be this item. */
const MIN_CLIP_WORDS = 3
/** And their share of the item's words, so a long decision needs more than three common ones. */
const MIN_CLIP_SHARE = 0.25

/** The item's own words (headline and decision), without the ones nearly every item uses. */
function itemWords(itemText: string): Set<string> {
  return new Set(
    itemTokens(itemText)
      .filter((t) => !ITEM_STOPWORDS.has(t) && (t.length >= 4 || /\d{2,}/.test(t)))
      .map(stem)
      .filter((t) => t.length >= 3 || /\d/.test(t)),
  )
}

/**
 * The moment the page plays from (#5569): where the words say the meeting takes the item up (`findItemStart`), else the
 * start `decision_clip` gives, but only when the item's own words are heard there. Null when neither can be trusted.
 *
 * On 2026-12-29, of 60 clips with a transcript, `findItemStart` also found the item in 12. It agreed with the clip within
 * 4 seconds in 6; in the other 6 the clip was wrong by 5 to 40 minutes (one started at the opening prayer).
 */
export function itemMoment(cues: Cue[], itemText: string, clipStart?: number | null): ItemStart | null {
  const found = findItemStart(cues, itemText)
  if (found || clipStart == null) return found
  const words = itemWords(itemText)
  const heard = new Set<string>()
  const windowIndices: number[] = []
  cues.forEach((c, i) => {
    if (c.start < clipStart - 5 || c.start > clipStart + ITEM_WINDOW) return
    for (const t of itemTokens(c.text)) if (words.has(stem(t))) heard.add(stem(t))
    if (c.start <= clipStart + 15) windowIndices.push(i)
  })
  if (windowIndices.length === 0 || heard.size < MIN_CLIP_WORDS || heard.size < MIN_CLIP_SHARE * words.size) return null
  return { startSeconds: clipStart, windowIndices }
}
