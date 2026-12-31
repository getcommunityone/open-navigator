// "Said in this clip" in Details (#5591): the caption lines between the clip's start and end. One transcript is about 140 KB,
// so it is asked for only when Details opens, and its room is kept until it comes, so the links below don't move under a finger.
// With no timed captions there is nothing here, never a stand-in: the API says so at once.
import { useId, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import type { Reel } from '../../utils/reels'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { DARK_LOADING } from './map/mapColors'
import { saidInClip, transcriptQuery } from './clipWords'

const WHAT = 'the words said in this clip'

/** `dark`: on the black page beside the clip (#5861), where it has the room to be read whole. */
export default function SaidInClip({ reel, dark = false }: { reel: Pick<Reel, 'videoId' | 'start' | 'end'>; dark?: boolean }) {
  const titleId = useId()
  const { data, isPending, isError, refetch } = useQuery(transcriptQuery(reel.videoId))
  const said = useMemo(() => saidInClip(data?.segments ?? [], reel.start, reel.end), [data, reel.start, reel.end])
  if (isPending) return <PanelSkeleton className={dark ? DARK_LOADING : 'mt-4'} what={WHAT} minHeight={224} />
  if (isError && !data) return <LoadError className={dark ? '!text-stone-200' : 'mt-4'} what={WHAT} onRetry={() => void refetch()} />
  if (!said) return null
  return (
    <section aria-labelledby={titleId} className={dark ? '' : 'mt-4'} data-testid="reel-said">
      <h3 id={titleId} className={dark ? 'm-0 text-[17px] font-bold' : 'text-base font-bold'}>Said in this clip</h3>
      <p className={dark ? 'm-0 text-sm text-stone-300' : 'text-sm text-stone-600'}>Machine-made captions, may have mistakes{said.leftOut && '. “…” is where words are left out for privacy'}</p>
      {/* A minute of talk is about 20 lines on a phone: it scrolls here, so the links below stay in reach. The
          height ends halfway down a line, which shows there is more. */}
      <div role="group" aria-labelledby={titleId} tabIndex={0} className={`mt-2 overflow-y-auto rounded-xl px-3 py-2 ${dark ? 'max-h-[240px] bg-[#1c1917] text-stone-100 [scrollbar-color:#57534e_transparent]' : 'max-h-[168px] bg-stone-100'}`}>
        <p className="text-[15px] leading-relaxed">{said.text}</p>
      </div>
    </section>
  )
}
