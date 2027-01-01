// One clip in a list of the Topic map (#5525) or of the search (#5589): its still, what was decided, and when. Pressing it
// plays the clip in Reels.
import { useState } from 'react'
import { Play } from 'lucide-react'
import type { ReelClip } from '../../../api/reels'
import { formatDateOnly } from '../../../lib/dates'
import { excerptAroundMark, highlightSnippet } from '../../../lib/highlight'
import { themeLabel } from '../../../lib/themeLabel'
import { formatTimestamp } from '../../../lib/timestamp'
import { INITIAL_THUMBNAIL_STATE, onThumbnailError, onThumbnailLoad } from '../../../lib/youtubeThumbnail'
import { markWords } from '../../../utils/reelChoice'
import { CLIP_DATE, reelFromClip, topicSaid, viralBadgeLabel, type Reel } from '../../../utils/reels'
import { fileStill } from '../clipStill'

export interface RowProps {
  /** The clip the reader was on when they opened the map. */
  currentId: string
  onPlay: (reel: Reel) => void
  /** The town and date over the clip's time, for a list that mixes meetings. */
  showPlace?: boolean
}

export default function MomentRow({ clip, currentId, onPlay, note, showPlace = false, still = false, card = false, placeFirst = false, search }: RowProps & {
  clip: ReelClip & { theme?: string | null }
  /** A line over the headline; the clip's theme when none is given. */
  note?: string | null
  still?: boolean
  /** For a grid: a picture over its words from 1024 px, and never the clip's time, which says nothing outside its meeting (#5834). */
  card?: boolean
  /** For the clips of one topic: a topic clip is headed by its town. */
  placeFirst?: boolean
  /** The words searched: marked in the headline and the place, with the decision's sentence when it is what matched. */
  search?: string
}) {
  const [picture, setPicture] = useState(INITIAL_THUMBNAIL_STATE)
  const reel = reelFromClip(clip)
  if (!reel) return null
  const current = reel.id === currentId
  // A topic clip's headline is only the topic's name: how often it is said is why the clip is here.
  const said = reel.kind === 'topic' ? topicSaid(reel) : null
  const time = formatTimestamp(reel.start)
  const over = note === undefined ? themeLabel(clip.theme) : note
  // In a list of one topic every headline would be that topic's name, so the town leads (#5834).
  const placeLeads = placeFirst && said !== null && Boolean(reel.place)
  const where = [!placeLeads && reel.place, formatDateOnly(reel.date, CLIP_DATE), search && reel.bodyName].filter(Boolean).join(' · ')
  const mark = (text: string) => (search ? highlightSnippet(markWords(text, search)) : text)
  const matched = clip.matched_text
  const src = reel.player === 'youtube' ? `https://i.ytimg.com/vi/${encodeURIComponent(reel.videoId)}/mqdefault.jpg` : fileStill(reel)
  const sentence = matched && matched.split(/<\/?mark>/).join('') !== reel.headline ? matched : null
  return (
    <li>
      <button
        type="button"
        onClick={() => onPlay(reel)}
        aria-current={current ? 'true' : undefined}
        data-testid="map-moment"
        className={`flex min-h-[52px] w-full items-center gap-3 rounded-lg border px-3 py-2 text-left ${card ? 'lg:h-full lg:flex-col lg:items-stretch lg:justify-start lg:gap-2 lg:overflow-hidden lg:p-0 lg:pb-3' : ''} ${current ? 'border-amber-300 bg-[#2b2413]' : 'border-[#2c3a38] bg-[#16211f] hover:bg-[#1d2b29]'}`}
      >
        {still && (
          <span className={`relative block h-[52px] w-[92px] shrink-0 overflow-hidden rounded bg-stone-900 ${card ? 'lg:aspect-video lg:h-auto lg:w-full lg:rounded-none' : ''}`} aria-hidden="true">
            {src && picture.idx === 0 && (
              <img src={src} alt="" loading="lazy" className="h-full w-full object-cover" onLoad={(e) => { const { naturalWidth } = e.currentTarget; setPicture((s) => onThumbnailLoad(s, { naturalWidth })) }} onError={() => setPicture(onThumbnailError)} />
            )}
            <span className="absolute inset-0 grid place-items-center bg-black/30"><Play size={18} fill="white" className="text-white" /></span>
          </span>
        )}
        <span className={`min-w-0 flex-1 ${card ? 'lg:px-3' : ''}`}>
          {reel.kind === 'viral' ? (
            <span className="mb-0.5 inline-block rounded bg-amber-300 px-1.5 py-0.5 text-xs font-bold leading-tight text-stone-900" data-testid="moment-viral-badge">
              {viralBadgeLabel(reel.viralViewCount)}
            </span>
          ) : over && <span className="block text-[13px] font-semibold leading-snug text-stone-300">{over}</span>}
          <span className="block text-[15px] font-semibold leading-snug text-white">{placeLeads ? reel.place : mark(reel.headline)}</span>
          {said && <span className="mt-0.5 block text-sm leading-snug text-stone-200">{said}</span>}
          {sentence && <span className="mt-0.5 block text-sm leading-snug text-stone-200">{highlightSnippet(excerptAroundMark(sentence, 130))}</span>}
          {showPlace && where && <span className="block text-[13px] leading-snug text-stone-300">{mark(where)}</span>}
          {current && <span className="block text-[13px] font-semibold leading-snug text-amber-300">The clip you were on</span>}
        </span>
        {!card && (
          <span className={`shrink-0 text-sm font-bold tabular-nums ${current ? 'text-amber-300' : 'text-teal-300'}`}>
            <span className="sr-only">Plays from </span>{time}
          </span>
        )}
      </button>
    </li>
  )
}

export function MomentList({ clips, label, ...row }: RowProps & { clips: readonly (ReelClip & { theme?: string | null })[]; label: string; note?: string | null; still?: boolean; search?: string }) {
  return (
    <ul aria-label={label} className="m-0 flex list-none flex-col gap-2 p-0">
      {clips.map((c) => <MomentRow key={c.reel_id} clip={c} {...row} />)}
    </ul>
  )
}
