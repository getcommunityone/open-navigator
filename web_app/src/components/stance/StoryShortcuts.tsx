import { useEffect, useRef } from 'react'
import { useLocation as useSavedLocation } from '../../contexts/LocationContext'
import { track } from '../../lib/analytics'
import { SHORTCUT_SCREENS, type StoryShortcut } from '../../utils/storyShortcuts'
import { useScrollEdges } from '../../hooks/useScrollEdges'

interface Props {
  /** The story's screens, in order: a shortcut shows only when the story has its screen. */
  screens: readonly { id: string }[]
  active: number
  onJump: (index: number) => void
  /** The story's place, so Near me knows whether it already shows the reader's. */
  stateCode: string | null | undefined
  city: string | null
  onApply: (stateCode: string | null, city: string | null) => void
  /** Opens the story's own place control, for a reader with no saved place. */
  onAskPlace: () => void
}

/**
 * #4256: the five things most readers came for, near the top of every story. Each opens a screen the story already has, at
 * that screen's own address (`?screen=`). "Near me" sets the story to the reader's saved town, or asks for one; nothing is
 * looked up and no location is read. No screen is removed: the segments (wide) and the list of screens (phone) keep them all.
 */
export default function StoryShortcuts({ screens, active, onJump, stateCode, city, onApply, onAskPlace }: Props) {
  const { location: saved } = useSavedLocation()
  const savedState = saved?.state && /^[A-Za-z]{2}$/.test(saved.state) ? saved.state.toUpperCase() : null
  const near = () => {
    const here = savedState === (stateCode ?? null) && (saved?.city || null) === city
    if (savedState && !here) onApply(savedState, saved?.city || null)
    else onAskPlace()
  }
  const open = (s: StoryShortcut) => screens.findIndex((x) => s.screens.includes(x.id))
  // #4568: on a narrow phone the row scrolls sideways; the cut-off edge fades so the reader sees there is more.
  const row = useRef<HTMLUListElement>(null)
  useScrollEdges(row)
  return (
    <nav className="story-shortcuts" aria-label="Story shortcuts" data-testid="story-shortcuts">
      <ul ref={row}>
        {SHORTCUT_SCREENS.map((s) => {
          if (s.id === 'near-me') {
            return (
              <li key={s.id}>
                <button type="button" onClick={near} data-shortcut={s.id}>
                  {s.label}
                </button>
              </li>
            )
          }
          const at = open(s)
          if (at < 0) return null
          return (
            <li key={s.id}>
              <button type="button" aria-current={at === active ? 'step' : undefined} onClick={() => onJump(at)} data-shortcut={s.id}>
                {s.label}
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

/** How long "What you can do" has to stay open to count as reached, so a jump past it doesn't. */
const REACHED_MS = 1000

/**
 * #4256: `story_started` once per story opened, and `story_completed` once when the reader reaches "What you can do". A change
 * of place or screen is the same story. Only the story's topic is sent.
 */
export function useStoryEvents(topic: string | null | undefined, activeId: string | undefined): void {
  const started = useRef<string | null>(null)
  const completed = useRef<string | null>(null)
  useEffect(() => {
    if (!topic || started.current === topic) return
    started.current = topic
    completed.current = null
    track('story_started', { topic })
  }, [topic])
  useEffect(() => {
    if (!topic || activeId !== 'next-steps' || completed.current === topic) return
    const t = window.setTimeout(() => {
      completed.current = topic
      track('story_completed', { topic })
    }, REACHED_MS)
    return () => window.clearTimeout(t)
  }, [topic, activeId])
}
