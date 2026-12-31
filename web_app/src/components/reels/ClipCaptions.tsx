// The words being said, large, a few at a time, with the one being said lit (#5749). They sit under the video, never on it:
// YouTube doesn't allow anything over its player. With no timed captions, or a player that doesn't say where it is, there is
// nothing here and YouTube's own captions stay on. Screen readers skip it: the recording already says the words.
import { useEffect, useMemo, useState, type RefObject } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Captions, CaptionsOff } from 'lucide-react'
import type { Reel } from '../../utils/reels'
import { captionPhrases, LEFT_OUT, phraseAt, transcriptQuery, type CaptionPhrase } from './clipWords'
import type { PlayerClock } from './useClipPlayer'

const KEY = 'reel-captions-off'
const OUTLINE = '[-webkit-text-stroke:7px_#000] [paint-order:stroke_fill]'

function savedOff(): boolean {
  try {
    return window.localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}

export function CaptionLine({ phrase, word }: { phrase: CaptionPhrase; word: number }) {
  // Our own note, not a word anyone said: small and quiet, so it can't be read as the caption.
  if (phrase.words[0].text === LEFT_OUT) return <p aria-hidden="true" className="m-0 text-center text-[15px] font-semibold text-stone-300" data-testid="reel-caption">{LEFT_OUT}</p>
  return (
    <p aria-hidden="true" className={`whitespace-nowrap text-center text-[30px] font-black leading-none tracking-tight [font-family:"Arial_Black","Archivo_Black","Source_Sans_3",system-ui,sans-serif] [@media(max-height:620px)]:text-[24px] ${OUTLINE}`} data-testid="reel-caption">
      {phrase.words.map((w, i) => (
        <span key={w.start} className={`inline-block px-[0.14em] motion-safe:transition-transform motion-safe:duration-100 ${i === word ? 'text-[#fde047] motion-safe:scale-110' : 'text-white'}`} data-lit={i === word || undefined}>
          {w.text}
        </span>
      ))}
    </p>
  )
}

export default function ClipCaptions({ reel, clock, running, showOwnCaptions }: {
  reel: Pick<Reel, 'videoId' | 'start' | 'end'>
  clock: RefObject<PlayerClock | null>
  running: boolean
  showOwnCaptions: (on: boolean) => void
}) {
  const { data } = useQuery(transcriptQuery(reel.videoId))
  const phrases = useMemo(() => captionPhrases(data?.segments ?? [], reel.start, reel.end), [data, reel.start, reel.end])
  const [off, setOff] = useState(savedOff)
  const [now, setNow] = useState<{ phrase: CaptionPhrase; word: number } | null>(null)
  const [heard, setHeard] = useState(false)
  useEffect(() => {
    if (off || !phrases.length) return
    const tick = () => {
      const at = clock.current
      if (!at) return
      setHeard(true)
      // The player says where it is a few times a second: between two answers the time that passed is added.
      const next = phraseAt(phrases, at.second + (running ? Math.min((performance.now() - at.heard) / 1000, 1.5) : 0))
      setNow((was) => (was?.phrase === next?.phrase && was?.word === next?.word ? was : next))
    }
    tick()
    const timer = window.setInterval(tick, 60)
    return () => window.clearInterval(timer)
  }, [off, phrases, running, clock])
  const ours = heard && !off
  useEffect(() => {
    if (heard) showOwnCaptions(!ours)
    // YouTube's come back when ours go: one player serves every clip, and the next may have none of ours (#5900).
    return () => {
      if (ours) showOwnCaptions(true)
    }
    // Only when ours come or go: the function is a new one on each render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [heard, ours])
  if (!phrases.length) return null
  const toggle = () => {
    setOff(!off)
    try {
      window.localStorage.setItem(KEY, off ? '0' : '1')
    } catch {
      // Private browsing: the choice lasts for this clip.
    }
  }
  const Icon = off ? CaptionsOff : Captions
  return (
    <div className="relative mb-auto flex h-14 w-full shrink-0 items-center justify-center overflow-hidden px-11 [@media(max-height:620px)]:h-11" data-testid="reel-captions">
      {!off && now && <CaptionLine {...now} />}
      <button type="button" onClick={toggle} aria-pressed={!off} aria-label="Captions" title={off ? 'Turn captions on' : 'Turn captions off'} className="absolute right-0 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center text-stone-300 hover:text-white">
        <Icon size={20} aria-hidden="true" />
      </button>
    </div>
  )
}
