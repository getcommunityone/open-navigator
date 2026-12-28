// The feed's Reels strip (wide screens only, so a phone's home asks for no clips): three clips, each opening /reels.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchReels } from '../../api/reels'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { reelFromClip } from '../../utils/reels'

function Strip() {
  const { data } = useQuery({
    queryKey: ['reels', 'strip'],
    queryFn: () => fetchReels({ limit: 3 }),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const reels = (data?.items ?? []).flatMap((c) => reelFromClip(c) ?? [])
  if (reels.length === 0) return null
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4" aria-labelledby="feed-reels-h">
      <h2 id="feed-reels-h" className="font-display text-lg font-bold text-stone-900">Reels</h2>
      <ul className="mt-2 grid list-none grid-cols-3 gap-2 p-0">
        {reels.map((r) => (
          <li key={r.id}>
            <Link to={`/reels?reel=${encodeURIComponent(r.id)}`} className="relative block overflow-hidden rounded-lg bg-stone-900" style={{ aspectRatio: '9 / 16' }} aria-label={[`Clip: AI summary: ${r.headline}`, r.place].filter(Boolean).join(', ')}>
              <img src={`https://i.ytimg.com/vi/${encodeURIComponent(r.videoId)}/hqdefault.jpg`} alt="" className="h-full w-full object-cover" loading="lazy" />
              {r.place && <span className="absolute inset-x-0 bottom-0 bg-black/70 px-1 py-0.5 text-[11px] font-semibold text-white">{r.place}</span>}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

export default function ReelsStrip() {
  const wide = useMediaQuery('(min-width: 1200px)')
  return wide ? <Strip /> : null
}
