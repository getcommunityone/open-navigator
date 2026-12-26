// The feed's Reels strip (wide screens only, so a phone's home asks for no transcripts): three clips, each opening /reels.
import { Link } from 'react-router-dom'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { useReels, type ReelTopic } from './useReels'

function Strip({ topics }: { topics: readonly ReelTopic[] }) {
  const { reels } = useReels(topics, 3)
  if (reels.length === 0) return null
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4" aria-labelledby="feed-reels-h">
      <h2 id="feed-reels-h" className="font-display text-lg font-bold text-stone-900">Reels</h2>
      <ul className="mt-2 grid list-none grid-cols-3 gap-2 p-0">
        {reels.map((r) => (
          <li key={r.id}>
            <Link to={`/reels?reel=${encodeURIComponent(r.id)}`} className="relative block overflow-hidden rounded-lg bg-stone-900" style={{ aspectRatio: '9 / 16' }} aria-label={`Clip: ${r.title}, ${r.place}`}>
              <img src={`https://i.ytimg.com/vi/${encodeURIComponent(r.videoId)}/hqdefault.jpg`} alt="" className="h-full w-full object-cover" loading="lazy" />
              <span className="absolute inset-x-0 bottom-0 bg-black/70 px-1 py-0.5 text-[11px] font-semibold text-white">{r.place}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

export default function ReelsStrip({ topics }: { topics: readonly ReelTopic[] }) {
  const wide = useMediaQuery('(min-width: 1200px)')
  return wide && topics.length > 0 ? <Strip topics={topics} /> : null
}
