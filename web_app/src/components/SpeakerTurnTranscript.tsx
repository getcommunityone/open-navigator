import { useMemo, useState } from 'react'
import { MagnifyingGlassIcon, PlayIcon } from '@heroicons/react/24/outline'
import { TRANSCRIPT_LIST_HEIGHT, useFollowRow } from '../hooks/useFollowRow'
import HowCalculated from './stance/HowCalculated'
import { formatTimestamp } from '../lib/timestamp'
import { findWords, sayWords } from '../lib/topicWords'
import { MarkedText, useTopicFilter } from './meeting/TopicFilter'

/**
 * The speaker-turn transcript under a meeting's summary (#3090 part 2): who spoke, what they said, and when; click a
 * turn to jump the video there.
 *
 * Turns come from GET /api/meeting/{id}/turns (public.meeting_reading_turn), already privacy-filtered: officials are
 * named only when our roster confirms them, residents show as "First L." or by role only, a word that might name a
 * private person arrives as "[name]" in the text (#3191) and is shown as written, and a turn the filter can't check comes
 * with `text: null` ("held back"). Consecutive turns by the same speaker read as one block.
 */
export type SpeakerRole = 'official' | 'staff' | 'public' | 'unknown'

export interface SpeakerTurn {
  turn_id: string
  start_seconds: number
  end_seconds?: number | null
  speaker_label?: string | null
  speaker_role: SpeakerRole
  speaker_display?: string | null
  text?: string | null
}

/** One speaker's unbroken run of turns. `parts` keeps each turn's text; null where it was held back. */
export interface TurnBlock {
  key: string
  start: number
  role: SpeakerRole
  display: string | null
  parts: (string | null)[]
}

export const HELD_BACK_TEXT = 'held back for privacy'

export const TRANSCRIPT_HOW_LINES = [
  'An AI transcript of the recording, split into turns by speaker.',
  'Officials are named only when our list of the government’s officials confirms the name. Residents show as first name and last initial, or by role only.',
  'A word that might name a private person shows as [name]. A turn we can’t check is held back, and turns flagged as a minor, a student or a personal matter are left out.',
  'A computer wrote it, so it may contain errors. The recording above is the record.',
]

const ROLE_LABEL: Record<SpeakerRole, string> = {
  official: 'Official',
  staff: 'Staff',
  public: 'Public speaker',
  unknown: 'Speaker',
}

/** "Official · Sam Smith", "Public speaker · Jane D.", or the role alone when no name may be shown. */
export function speakerLabel(role: SpeakerRole, display?: string | null): string {
  const r = ROLE_LABEL[role] ?? ROLE_LABEL.unknown
  const name = (display ?? '').trim()
  return name ? `${r} · ${name}` : r
}

/** Consecutive turns by the same speaker (same label, role and name) as one block, in time order. */
export function groupTurns(turns: SpeakerTurn[]): TurnBlock[] {
  const blocks: TurnBlock[] = []
  let prevKey: string | null = null
  for (const t of turns) {
    const role: SpeakerRole = ROLE_LABEL[t.speaker_role] ? t.speaker_role : 'unknown'
    const display = (t.speaker_display ?? '').trim() || null
    const who = `${t.speaker_label ?? ''}|${role}|${display ?? ''}`
    const text = (t.text ?? '').trim() || null
    if (blocks.length > 0 && who === prevKey) {
      blocks[blocks.length - 1].parts.push(text)
    } else {
      blocks.push({ key: t.turn_id, start: t.start_seconds, role, display, parts: [text] })
    }
    prevKey = who
  }
  return blocks
}

/** A block's parts as reading segments: each run of served turns joined into one text, each run of held-back turns
 * folded into one marker (null). */
export function blockSegments(parts: (string | null)[]): (string | null)[] {
  const out: (string | null)[] = []
  for (const p of parts) {
    const last = out.length > 0 ? out[out.length - 1] : undefined
    if (p === null) {
      if (last !== null) out.push(null)
    } else if (typeof last === 'string') {
      out[out.length - 1] = `${last} ${p}`
    } else {
      out.push(p)
    }
  }
  return out
}

/** Each block's served words as one line, a break where a turn was held back. */
export function blockLines(blocks: readonly TurnBlock[]): string[] {
  return blocks.map((b) => blockSegments(b.parts).filter((p) => p !== null).join(' | '))
}

/** Index of the block under the playhead: the last block starting at or before `seconds`; -1 before the first. */
export function activeBlockIndex(blocks: TurnBlock[], seconds: number): number {
  let lo = 0
  let hi = blocks.length - 1
  let found = -1
  while (lo <= hi) {
    const mid = (lo + hi) >> 1
    if (blocks[mid].start <= seconds + 0.25) {
      found = mid
      lo = mid + 1
    } else {
      hi = mid - 1
    }
  }
  return found
}

export default function SpeakerTurnTranscript({
  turns,
  playedSeconds = 0,
  follow = true,
  onSeek,
}: {
  turns: SpeakerTurn[]
  playedSeconds?: number
  /** False while the transcript is out of sight, behind another tab. */
  follow?: boolean
  onSeek: (seconds: number) => void
}) {
  const [query, setQuery] = useState('')
  const blocks = useMemo(() => groupTurns(turns), [turns])
  const activeIndex = useMemo(() => activeBlockIndex(blocks, playedSeconds), [blocks, playedSeconds])

  // On one of the meeting's topics (#5835), only the turns that use the topic's words.
  const words = useTopicFilter()?.words ?? null
  const onTopic = useMemo(() => (words ? findWords(blockLines(blocks), words) : null), [blocks, words])

  const visible = useMemo(() => {
    const all = blocks.map((block, idx) => ({ block, idx })).filter(({ idx }) => !onTopic || onTopic[idx])
    const q = query.trim().toLowerCase()
    if (!q) return all
    return all.filter(({ block }) => block.parts.some((p) => p !== null && p.toLowerCase().includes(q)))
  }, [blocks, query, onTopic])

  const followTurn = useFollowRow(activeIndex, follow && !query.trim() && !onTopic)

  return (
    <div className="mt-5" data-testid="speaker-turn-transcript">
      <div className="mb-2 flex items-center justify-between gap-3">
        <h3 className="flex items-center gap-1.5 text-sm font-semibold text-gray-900">
          Transcript
          <HowCalculated caption={{ method: TRANSCRIPT_HOW_LINES.join(' '), basis: null }} />
          <span className="ml-1 font-normal text-gray-500">
            {onTopic && words
              ? `${onTopic.filter(Boolean).length.toLocaleString()} of ${blocks.length.toLocaleString()} turns mention ${sayWords(words)}`
              : `${blocks.length.toLocaleString()} turns`}{' '}
            · press one to play it
          </span>
        </h3>
      </div>

      <div className="relative mb-2">
        <MagnifyingGlassIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search the transcript…"
          className="w-full rounded-md border border-gray-200 py-2 pl-9 pr-3 text-sm focus:border-blue-400 focus:outline-none focus:ring-1 focus:ring-blue-400"
        />
      </div>

      <div
        {...followTurn}
        className={`${TRANSCRIPT_LIST_HEIGHT} divide-y divide-gray-50 overflow-y-auto rounded-md border border-gray-100`}
      >
        {visible.length === 0 ? (
          <div className="p-4 text-sm text-gray-500">{query.trim() ? `No turns match “${query}”.` : `No turn mentions ${sayWords(words ?? [])}.`}</div>
        ) : (
          visible.map(({ block, idx }) => {
            const isActive = idx === activeIndex
            return (
              <button
                key={block.key}
                data-active={isActive || undefined}
                type="button"
                onClick={() => onSeek(block.start)}
                data-speaker-role={block.role}
                className={`group flex w-full items-start gap-3 px-3 py-2.5 text-left transition-colors ${
                  isActive ? 'bg-blue-50' : 'hover:bg-gray-50'
                }`}
              >
                <span
                  className={`mt-0.5 inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 font-mono text-xs tabular-nums ${
                    isActive
                      ? 'bg-blue-600 text-white'
                      : 'bg-gray-100 text-gray-600 group-hover:bg-blue-100 group-hover:text-blue-700'
                  }`}
                >
                  <PlayIcon className="h-3 w-3" />
                  {formatTimestamp(block.start)}
                </span>
                <span className="min-w-0">
                  <span
                    className={`block text-xs font-semibold ${
                      block.role === 'official' || block.role === 'staff' ? 'text-[#1d6b5f]' : 'text-gray-500'
                    }`}
                  >
                    {speakerLabel(block.role, block.display)}
                  </span>
                  <span className={`block text-sm leading-relaxed ${isActive ? 'text-gray-900' : 'text-gray-700'}`}>
                    {blockSegments(block.parts).map((seg, i) =>
                      seg === null ? (
                        <em key={i} className="text-gray-500" data-testid="turn-held-back">
                          {i > 0 ? ' ' : ''}[{HELD_BACK_TEXT}]{' '}
                        </em>
                      ) : (
                        <span key={i}>
                          {i > 0 && ' '}
                          <MarkedText text={seg} marks={words && findWords([seg], words)[0]} />
                        </span>
                      ),
                    )}
                  </span>
                </span>
              </button>
            )
          })
        )}
      </div>
    </div>
  )
}
