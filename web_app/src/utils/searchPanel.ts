import type { Recent } from './recentSearches'

export interface PanelQuestion {
  question_id: string
  canonical_text: string
  discussion_meeting_count: number
}

export interface PanelResult {
  title: string
  subtitle?: string | null
  url?: string | null
}

export interface PanelOption {
  label: string
  detail?: string
  icon: 'recent' | 'search' | 'result' | 'visit' | 'town'
  /** Open this record; otherwise search for `words`. */
  url?: string
  kind?: string
  words?: string
}

export interface PanelGroup {
  title?: string
  /** A row of circles, for records opened before. */
  row?: boolean
  options: PanelOption[]
}

/** What an option does. The highlighted option is remembered by this, not by its position: a list that arrives late is
 * drawn above the others, and Enter must still do what was highlighted (#5568). */
export const optionKey = (o: PanelOption) => `${o.url ?? o.words ?? ''}|${o.label}`

/** The option after (or before) the highlighted one, round the ends. */
export function stepOption(options: readonly PanelOption[], active: string | null, step: 1 | -1): string | null {
  if (options.length === 0) return null
  const at = options.findIndex((o) => optionKey(o) === active)
  const next = at < 0 ? (step > 0 ? 0 : options.length - 1) : (at + step + options.length) % options.length
  return optionKey(options[next])
}

const KINDS: [string, string][] = [
  ['questions', 'Question'],
  ['topics', 'Topic'],
  ['causes', 'Cause'],
  ['leaders', 'Leader'],
  ['persons', 'Person'],
  ['organizations', 'Organization'],
  ['meetings', 'Meeting'],
  ['decisions', 'Decision'],
  ['events', 'Event'],
  ['jurisdictions', 'Town'],
  ['bills', 'Bill'],
]

/**
 * The words a question is about ("Should we build bike lanes and paths?" → "bike lanes"). Search finds words in
 * records; it can only match a question itself to a few decisions, so filtering by the question finds nothing in
 * most places.
 */
export const questionWords = (question: string) =>
  question
    .replace(/^should .*?\b(allow|build|use|award|fund|require|ban|expand|adopt|create|add|raise|cut)\s+/i, '')
    .replace(/^(new|more|the|a|an|automated)\s+/i, '')
    .replace(/\s+and paths\b/i, '')
    .replace(/\?\s*$/, '')

/**
 * What the search box offers. Empty: what was opened and searched before, then the questions the most recorded meetings
 * discussed. Typing: the towns the words or the ZIP name (#5568), a search for the words, matching questions and earlier
 * searches, then matching records.
 */
export function searchPanel(input: {
  query: string
  recent: Recent[]
  questions: PanelQuestion[]
  /** The most discussed in the scope, for an empty box. */
  top?: PanelQuestion[]
  /** The scope those are from: "National" or a state. */
  where?: string
  results?: Record<string, PanelResult[] | undefined>
  /** The towns that match what is typed (`utils/townSuggestions`). */
  towns?: PanelOption[]
}): PanelGroup[] {
  const typed = input.query.trim()
  const top = [...input.questions].sort((a, b) => b.discussion_meeting_count - a.discussion_meeting_count)
  const ask = (q: PanelQuestion): PanelOption => ({ label: q.canonical_text, icon: 'search', words: questionWords(q.canonical_text) })
  const again = (r: Recent): PanelOption => ({ label: r.label, icon: 'recent', words: r.label })
  const searched = input.recent.filter((r) => !r.url)
  let groups: PanelGroup[]

  if (typed.length < 2) {
    const visits = input.recent.filter((r) => r.url).slice(0, 5)
    groups = [
      { title: 'Recent', row: true, options: visits.map((r) => ({ label: r.label, icon: 'visit', url: r.url, kind: r.kind })) },
      { title: visits.length ? undefined : 'Recent', options: searched.slice(0, 3).map(again) },
      {
        title: input.where ? `Try searching for · ${input.where}` : 'Try searching for',
        options: [...(input.top ?? input.questions)].sort((a, b) => b.discussion_meeting_count - a.discussion_meeting_count).slice(0, 5).map(ask),
      },
    ]
  } else {
    const words = typed.toLowerCase().split(/\s+/)
    const has = (text: string) => words.every((w) => text.toLowerCase().includes(w))
    const asked = top.filter((q) => has(q.canonical_text)).slice(0, 4)
    groups = [
      { title: 'Towns', options: input.towns ?? [] },
      {
        options: [
          { label: `Search all results for “${typed}”`, icon: 'search', words: typed },
          ...searched.filter((r) => has(r.label) && r.label.toLowerCase() !== typed.toLowerCase()).slice(0, 2).map(again),
        ],
      },
      { title: 'Recommended questions', options: asked.map(ask) },
      {
        title: 'Matches',
        options: KINDS.flatMap(([key, kind]) =>
          // A question already listed above is not listed twice.
          (input.results?.[key] ?? [])
            .filter((r) => r.url && !asked.some((q) => q.canonical_text === r.title))
            .slice(0, 2)
            .map((r): PanelOption => ({ label: r.title, detail: r.subtitle ?? undefined, icon: 'result', url: r.url!, kind })),
        ),
      },
    ]
  }
  return groups.filter((g) => g.options.length > 0)
}
