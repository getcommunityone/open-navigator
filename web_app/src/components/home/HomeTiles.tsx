// Home's three picture tiles under the quotes (#5532, from the prototypes of 2026-12-28): Reels, Maps and the weekly email.
// Each opens a page of ours in the same tab. They replaced the clips card, the Maps card and the two links to an edition.
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Clapperboard, Mail, Map as MapIcon } from 'lucide-react'
import { fetchEditionList, fetchEditionSample, type EditionSample } from '../../api/editions'
import type { PlacePhoto } from '../../api/placePhoto'
import { fetchReels } from '../../api/reels'
import { DATA_EXPLORER_ENTRY } from '../../utils/dataExplorerPaths'
import { reelFromClip } from '../../utils/reels'
import StoryPicture, { PictureNote } from '../StoryPicture'
import type { HomeTown } from './HomeHero'

/** Where the weekly email tile goes, and the plain words under its name. */
export interface WeeklyTile {
  to: string
  words: string
}

/**
 * A real edition to look at when the reader has no town, or their town has none yet (#5489): named by its place. Null until
 * the API has named one.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function weeklySample(sample: EditionSample | undefined): WeeklyTile | null {
  if (!sample?.jurisdiction_id || !sample.week_start) return null
  return {
    to: `/this-week/${encodeURIComponent(sample.jurisdiction_id)}/${encodeURIComponent(sample.week_start)}`,
    words: sample.display_name ? `See a sample: ${sample.display_name}` : 'See a sample',
  }
}

/** The town's own edition when it has one, else the sample. */
// eslint-disable-next-line react-refresh/only-export-components
export function weeklyTile(town: HomeTown | null, placeId: string | undefined, hasEdition: boolean, sample: EditionSample | undefined): WeeklyTile | null {
  if (town && placeId && hasEdition) return { to: `/this-week/${encodeURIComponent(placeId)}`, words: `See this week’s edition for ${town.name}` }
  return weeklySample(sample)
}

/** One clip and the count of all of them: the picture and the words of the Reels tile come from one answer. */
// eslint-disable-next-line react-refresh/only-export-components
export const reelsTileQuery = {
  queryKey: ['reels', 'tile'] as const,
  queryFn: () => fetchReels({ limit: 1 }),
  staleTime: 10 * 60_000,
  retry: 1,
}

const still = (videoId: string) => `https://i.ytimg.com/vi/${encodeURIComponent(videoId)}/hqdefault.jpg`

function Tile({ to, icon, name, words, picture, testId }: { to: string; icon: ReactNode; name: string; words?: string; picture: ReactNode; testId: string }) {
  return (
    <li className="min-w-0">
      <Link
        to={to}
        data-testid={testId}
        className="group relative flex h-[124px] flex-col justify-end overflow-hidden rounded-2xl bg-[#134e4a] p-3 text-white no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700 min-[900px]:h-[150px] min-[900px]:p-4"
      >
        <span className="absolute inset-0 [&>img]:h-full [&>img]:w-full [&>img]:object-cover [&>img]:transition-transform motion-safe:group-hover:[&>img]:scale-105" aria-hidden="true">{picture}</span>
        <span className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/50 to-black/10" aria-hidden="true" />
        <span className="relative flex items-center gap-2 text-[15px] font-bold leading-tight min-[900px]:text-xl">
          <span className="max-[479px]:hidden" aria-hidden="true">{icon}</span>
          {name}
        </span>
        {words && <span className="relative mt-0.5 line-clamp-2 text-xs font-semibold leading-snug text-stone-100 min-[900px]:text-sm">{words}</span>}
      </Link>
    </li>
  )
}

/** The drawing. Pure, so it is tested without a request. A tile whose page has nothing to show is left out. */
export function HomeTilesView({ clipVideoId, clips, weekly, photo }: {
  /** The newest clip's recording, for the Reels tile's picture. */
  clipVideoId: string | null
  /** How many clips the API serves: null while it loads. */
  clips: number | null
  weekly: WeeklyTile | null
  /** The reader's town's own photo, credited in the picture card at the top. */
  photo: PlacePhoto | null | undefined
}) {
  const drawn = !photo && weekly
  return (
    <section className="mx-auto max-w-[1240px] px-4 pt-3 min-[900px]:px-6 min-[900px]:pt-4" aria-label="Reels, Maps and the weekly email" data-testid="home-tiles">
      <ul className="grid list-none grid-flow-col gap-2 p-0 [grid-auto-columns:minmax(0,1fr)] min-[900px]:gap-4">
        {clips !== 0 && (
          <Tile
            to="/reels"
            testId="home-tile-reels"
            icon={<Clapperboard size={22} />}
            name="Reels"
            words={clips ? `${clips.toLocaleString('en-US')} clips from public meetings` : undefined}
            picture={clipVideoId && <img src={still(clipVideoId)} alt="" loading="lazy" decoding="async" />}
          />
        )}
        {/* The outline of the states, in one colour: it shows no figure, so it has no key. */}
        <Tile to={DATA_EXPLORER_ENTRY} testId="home-tile-maps" icon={<MapIcon size={22} />} name="Maps" words="By state, county and topic" picture={<img src="/home/us-states.svg" alt="" loading="lazy" decoding="async" />} />
        {weekly && (
          <Tile
            to={weekly.to}
            testId="home-tile-weekly"
            icon={<Mail size={22} />}
            name="Weekly email"
            words={weekly.words}
            picture={photo ? <img src={photo.image_url} alt="" loading="lazy" decoding="async" /> : <StoryPicture name="public-meeting" sizes="(min-width: 900px) 400px, 33vw" />}
          />
        )}
      </ul>
      {drawn && <PictureNote className="mt-1.5" />}
    </section>
  )
}

export default function HomeTiles({ town, placeId, photo }: { town: HomeTown | null; placeId: string | undefined; photo: PlacePhoto | null | undefined }) {
  const reels = useQuery(reelsTileQuery)
  // The key is the town page's, so it is one request.
  const editions = useQuery({
    queryKey: ['editions', 'list', placeId],
    queryFn: () => fetchEditionList({ jurisdictionId: placeId! }),
    enabled: Boolean(placeId),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const hasEdition = (editions.data?.editions.length ?? 0) > 0
  // A sample is asked for only when the town has no edition of its own.
  const sample = useQuery({
    queryKey: ['editions', 'sample'],
    queryFn: fetchEditionSample,
    enabled: !hasEdition && !(placeId && editions.isPending),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const clip = (reels.data?.items ?? []).flatMap((c) => reelFromClip(c) ?? [])[0]
  return (
    <HomeTilesView
      clipVideoId={clip?.videoId ?? null}
      clips={reels.isPending ? null : (reels.data?.total ?? 0)}
      weekly={weeklyTile(town, placeId, hasEdition, sample.data)}
      photo={placeId ? photo : null}
    />
  )
}
