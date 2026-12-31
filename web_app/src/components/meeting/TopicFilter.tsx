import { createContext, useCallback, useContext, useMemo, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { pickTopic, pressTopic, topicShares, type TopicShare } from '../../lib/meetingBreakdown'
import { findWords, topicWords, type Marks } from '../../lib/topicWords'

/**
 * A meeting's page on one of its topics (#5835), from `?topic=`. The decisions and the transcript read this and keep only
 * what uses the topic's words. Outside a meeting's page there is none, and they show everything.
 */
export interface TopicFilterState {
  shares: TopicShare[]
  /** What the address asks for, and the topic of this meeting that is; null when the meeting has no such topic. */
  asked: string | null
  picked: TopicShare | null
  /** The words looked for. */
  looked: string[]
  /** The words the page is filtered to; null when nothing here uses them, and then the whole meeting shows. */
  words: string[] | null
  /** How many use them; null when we hold none of that kind for this meeting. */
  decisions: number | null
  lines: number | null
  /** What a line of the transcript is called: a speaker's turn or a caption's line. */
  noun: 'turn' | 'line'
  /** Where the transcript is on the page. */
  at: string
  loading: boolean
  /** The transcript could not be read just now, which is not the same as having none. */
  failed: boolean
  /** Turns a topic on, or off when it is on; null turns off whichever is. */
  press: (topic: TopicShare | null) => void
}

const Context = createContext<TopicFilterState | null>(null)

export function useTopicFilter(): TopicFilterState | null {
  return useContext(Context)
}

export interface TopicLines {
  lines: readonly string[]
  noun: 'turn' | 'line'
  /** Captions cut a phrase over two lines; a turn is whole. */
  across: boolean
  loading: boolean
  failed: boolean
  /** The id of the transcript's part of the page, when it isn't the player's own. */
  at?: string
}

export function TopicFilterProvider({
  topics,
  decisions = [],
  transcript,
  children,
}: {
  topics: readonly { topic: string; conversation_percentage?: number | null }[] | null | undefined
  decisions?: readonly { headline?: string | null; primary_theme?: string | null }[]
  transcript: TopicLines
  children: ReactNode
}) {
  const [params, setParams] = useSearchParams()
  const asked = params.get('topic')?.trim() || null
  const shares = useMemo(() => topicShares(topics), [topics])
  const picked = useMemo(() => pickTopic(asked, shares), [asked, shares])
  // `replace`: a filter is no step in the reader's history, so Back still leaves the page.
  const press = useCallback((topic: TopicShare | null) => setParams((prev) => pressTopic(prev, topic), { replace: true }), [setParams])
  const { lines, across, noun, loading, failed, at = 'transcript' } = transcript
  const found = useMemo(() => {
    const looked = picked ? topicWords(picked.label) : []
    const uses = (text?: string | null) => !!text && findWords([text], looked)[0] !== null
    return {
      looked,
      decisions: picked && decisions.length > 0 ? decisions.filter((d) => uses(d.primary_theme) || uses(d.headline)).length : null,
      lines: picked && lines.length > 0 ? findWords(lines, looked, across).filter(Boolean).length : null,
    }
  }, [picked, decisions, lines, across])
  const words = picked && (loading || (found.decisions ?? 0) + (found.lines ?? 0) > 0) ? found.looked : null
  return <Context.Provider value={{ shares, asked, picked, ...found, words, noun, at, loading, failed, press }}>{children}</Context.Provider>
}

/** A line of the record with the words that matched marked in it. */
export function MarkedText({ text, marks }: { text: string; marks?: Marks | null }) {
  if (!marks) return <>{text}</>
  const out: ReactNode[] = []
  let at = 0
  for (const [from, to] of marks) {
    if (from > at) out.push(text.slice(at, from))
    out.push(
      <mark key={from} className="rounded bg-yellow-200 px-0.5 text-gray-900">
        {text.slice(from, to)}
      </mark>,
    )
    at = to
  }
  return (
    <>
      {out}
      {text.slice(at)}
    </>
  )
}
