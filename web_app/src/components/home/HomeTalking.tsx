// "What people are talking about" on Home (#5566, from the prototypes of 2026-12-29): one count we hold, and a short list of
// our topics. It opens the page of that name (#5567), and the count is that page's own, from the same request, so the two
// can't differ.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, MessageSquareQuote } from 'lucide-react'
import type { DataCenterCommentMetrics } from '../../api/dataCenters'
import { fmt } from '../../utils/stanceGame'
import type { LiveStory } from '../../utils/storyNav'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { COMMENT_YEAR, DATA_CENTERS, SAY_PATH, sayHref } from '../say/sayWords'
import StoryPicture, { PictureNote } from '../StoryPicture'
import { topicPicture } from '../../utils/storyPictures'
import { commentMetricsQuery } from './HomeQuotes'
import { TOPIC_STILLS, stillStyle } from './topicStills'

/** The topics the card may list, in this order (#5566). One shows only while we have a page and real meetings for it. */
// eslint-disable-next-line react-refresh/only-export-components
export const TALKING_TOPICS = ['data-centers', 'license-plate-readers', 'short-term-rentals', 'guns', 'pickleball', 'water-fluoridation'] as const

/** The question on each topic's card, as ChatGPT's prototype asks it (V21). Neutral: it never says what a town should do. */
const TOPIC_QUESTIONS: Record<(typeof TALKING_TOPICS)[number], string> = {
  'data-centers': 'How do towns decide on data centers?',
  'license-plate-readers': 'How are license plate cameras approved?',
  'short-term-rentals': 'How do towns regulate short-term rentals?',
  guns: 'What do councils decide about firearms?',
  pickleball: 'Where do towns put pickleball courts?',
  'water-fluoridation': 'How do towns decide on fluoride in water?',
}

/** Those of the short list that are live, under the name their own page has. */
// eslint-disable-next-line react-refresh/only-export-components
export const talkingTopics = (live: readonly LiveStory[]): LiveStory[] => TALKING_TOPICS.flatMap((id) => live.find((t) => t.id === id) ?? [])

/** "2,297 speakers on data centers, at 149 local governments in 2026"; words with no number when we don't hold one. A town's
 *  count names the town its governments serve: they are its own, its county's and its school boards' (#5831). */
// eslint-disable-next-line react-refresh/only-export-components
export function talkingLine(m: Pick<DataCenterCommentMetrics, 'comments' | 'governments' | 'town'> | undefined, state?: string | null): string {
  if (!m || !(m.comments > 0) || !(m.governments > 0)) return 'Public speakers, in their own words'
  const speakers = m.comments === 1 ? '1 speaker' : `${fmt(m.comments)} speakers`
  const where = m.governments === 1 ? '1 local government' : `${fmt(m.governments)} local governments`
  if (m.town) return `${speakers} on data centers, at ${where} serving ${m.town.name}, ${STATE_CODE_TO_NAME[m.town.state_code] ?? m.town.state_code}, in ${COMMENT_YEAR}`
  return `${speakers} on data centers, at ${where} in ${state ? `${STATE_CODE_TO_NAME[state] ?? state}, ` : ''}${COMMENT_YEAR}`
}

const box = 'h-16 w-16 flex-none rounded-xl min-[900px]:h-[72px] min-[900px]:w-[72px]'

/** A topic's picture: a real meeting where it came up, or its illustration when no still was chosen (#5771). */
function TopicPicture({ topic }: { topic: LiveStory }) {
  const still = TOPIC_STILLS[topic.id]
  if (!still) return <StoryPicture name={topicPicture({ query_id: topic.id, name: topic.title })} className={`!aspect-square ${box}`} sizes="128px" />
  return (
    <span className={`relative overflow-hidden bg-stone-200 ${box}`}>
      <img src={`https://i.ytimg.com/vi/${still.videoId}/maxresdefault.jpg`} alt="" loading="lazy" decoding="async" className="absolute" style={stillStyle(still)} data-topic-still={topic.id} />
    </span>
  )
}

/** Whose meetings the pictures are from. The AI credit shows only while a card still has an illustration. */
function TopicPictureCredit({ topics }: { topics: readonly LiveStory[] }) {
  const places = topics.flatMap((t) => TOPIC_STILLS[t.id]?.place ?? [])
  return (
    <>
      {places.length > 0 && <p className="mt-1.5 text-xs text-gray-600" data-testid="still-note">Pictures: public meetings in {places.join('; ')}</p>}
      {places.length < topics.length && <PictureNote className="mt-1.5" of={places.length ? 'Other' : undefined} />}
    </>
  )
}

const card = 'group flex h-full min-h-[84px] items-center gap-3 rounded-2xl border border-stone-200 bg-white p-2.5 text-stone-900 no-underline hover:border-teal-700 hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700'

/** `topics`: the picture cards under the banner, on the short Home. Without it the banner is one row in the feed. `waiting`: the topic
 *  list is still being read, so its room is held instead of showing part of it. `state`: the page is about one state or all of
 *  them (/meetings, #5596), so the count and the page it opens are that state's. `inFeed`: a row between two decisions (#5633),
 *  where a state with no speaker on record gives way to the whole country. `townId`: a reader's town (#5831): only it, its county
 *  and its school boards. With no speaker on record there, or until we know, nothing is drawn: it never widens. */
export default function HomeTalking({ topics, waiting = false, state: asked = null, townId = null, inFeed = false }: { topics?: readonly LiveStory[]; waiting?: boolean; state?: string | null; townId?: string | null; inFeed?: boolean }) {
  const own = useQuery(commentMetricsQuery(asked, townId))
  const none = inFeed && !townId && asked !== null && (own.isError || (own.isSuccess && !(own.data.comments > 0)))
  const country = useQuery({ ...commentMetricsQuery(null), enabled: none })
  const [q, state] = none ? [country, null] : [own, asked]
  const town = townId ? own.data?.town : null
  if (townId && !(town && own.data!.comments > 0)) return null
  const Title = inFeed ? 'h3' : 'h2'
  const inside = (
    <>
      <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#0f766e] text-white" aria-hidden="true"><MessageSquareQuote size={20} /></span>
      <span className="min-w-0 flex-1">
        <Title className="m-0 font-display text-lg font-bold leading-tight text-[#115e59] min-[900px]:text-xl">What people are talking about</Title>
        {/* Its room is held while the count loads, so nothing under it moves. */}
        <span className="block min-h-[40px] text-sm text-stone-700 min-[480px]:min-h-[20px]" data-testid="talking-line">{q.isPending ? '' : talkingLine(q.data, state)}</span>
      </span>
      <ChevronRight size={20} className="flex-none text-[#0f766e]" aria-hidden="true" />
    </>
  )
  const banner = 'flex min-h-[72px] items-center gap-3 border-l-4 border-l-[#0f766e] px-4 py-3 text-inherit no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal-700'
  const cards = topics && !waiting && topics.length > 0
  return (
    <section data-testid="home-talking">
      <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white">
        <Link to={town ? sayHref(DATA_CENTERS, town.state_code, town.name, town.jurisdiction_id) : state ? sayHref(DATA_CENTERS, state) : SAY_PATH} className={banner}>{inside}</Link>
      </div>
      {/* The cards' room is held, so the tiles under them don't move. */}
      {topics && waiting && <div className="mt-2 min-h-[268px] min-[900px]:mt-3 min-[900px]:min-h-[94px]" aria-hidden="true" data-testid="home-talking-waiting" />}
      {cards && (
        <>
          <ul className="mt-2 grid list-none gap-2 p-0 min-[900px]:mt-3 min-[900px]:grid-cols-3 min-[900px]:gap-3" aria-label="Topics" data-testid="home-talking-topics">
            {topics.map((t) => (
              <li key={t.id} className="min-w-0">
                <Link to={`/stories/${encodeURIComponent(t.id)}`} className={card}>
                  <TopicPicture topic={t} />
                  <span className="min-w-0 flex-1">
                    <span className="block text-[13px] font-semibold leading-tight text-[#0f766e]">{t.title}</span>
                    {t.id in TOPIC_QUESTIONS && (
                      <span className="mt-1 block font-display text-[17px] font-bold leading-snug">{TOPIC_QUESTIONS[t.id as keyof typeof TOPIC_QUESTIONS]}</span>
                    )}
                  </span>
                  <ChevronRight size={18} className="flex-none text-[#0f766e]" aria-hidden="true" />
                </Link>
              </li>
            ))}
          </ul>
          <TopicPictureCredit topics={topics} />
        </>
      )}
    </section>
  )
}
