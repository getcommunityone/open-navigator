// "Said in this clip" in Details (#5591): the caption lines between the clip's start and end. One transcript is about 140 KB,
// so it is asked for only when Details opens. With no timed captions there is nothing here, never a stand-in.
import { useId, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import type { Reel } from '../../utils/reels'
import { saidInClip, transcriptQuery } from './clipWords'

export default function SaidInClip({ reel }: { reel: Pick<Reel, 'videoId' | 'start' | 'end'> }) {
  const titleId = useId()
  const { data } = useQuery(transcriptQuery(reel.videoId))
  const said = useMemo(() => saidInClip(data?.segments ?? [], reel.start, reel.end), [data, reel.start, reel.end])
  if (!said) return null
  return (
    <section aria-labelledby={titleId} className="mt-4" data-testid="reel-said">
      <h3 id={titleId} className="text-base font-bold">Said in this clip</h3>
      <p className="text-sm text-stone-600">Machine-made captions, may have mistakes{said.leftOut && '. “…” is where words are left out for privacy'}</p>
      {/* A minute of talk is about 20 lines on a phone: it scrolls here, so the links below stay in reach. The
          height ends halfway down a line, which shows there is more. */}
      <div role="group" aria-labelledby={titleId} tabIndex={0} className="mt-2 max-h-[168px] overflow-y-auto rounded-xl bg-stone-100 px-3 py-2">
        <p className="text-[15px] leading-relaxed">{said.text}</p>
      </div>
    </section>
  )
}
