// "What people are talking about" (#5567): one topic, one place, and what public speakers said there. It brings together what the
// site already serves: the comment counts, the question readings, the quotes. Every word on it comes from the URL's topic and
// place, so what is written always matches what is picked. It never says what a place or the country thinks. A town in the
// address holds every part to that town, its county and its school boards (#5831), never to its state.
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicQuotes } from '../api/meetingQuotes'
import { fetchPlace } from '../api/places'
import { fetchQuestionReadings, fetchTopicTownSides } from '../api/questionReadings'
import type { DataCenterCommentMetrics } from '../api/dataCenters'
import ChartFrame from '../components/chart/ChartFrame'
import { commentMetricsQuery } from '../components/home/HomeQuotes'
import LoadError from '../components/loading/LoadError'
import PanelSkeleton from '../components/loading/PanelSkeleton'
import NeutralLineNote from '../components/NeutralLineNote'
import PageBreadcrumb from '../components/PageBreadcrumb'
import SayBars from '../components/say/SayBars'
import SayMeetings from '../components/say/SayMeetings'
import SayPicture from '../components/say/SayPicture'
import SayQuotes from '../components/say/SayQuotes'
import SaySides from '../components/say/SaySides'
import { atTown, cityCountyNote, companiesTitle, concernsTitle, DATA_CENTERS, governmentsWords, noneLine, placeWords, sayCounts, sayHref, sayScope, SAY_TEAL, SAY_TOPICS, scopeLabel, SHARE_FLOOR, STATE_CHOICES, type SayScope, type TopicSides } from '../components/say/sayWords'
import HowCalculated from '../components/stance/HowCalculated'
import { useMediaQuery } from '../hooks/useMediaQuery'

const STALE = 10 * 60_000
const CARD = 'min-w-0 rounded-2xl border border-stone-200 bg-white p-4 min-[900px]:p-5'
const H2 = 'm-0 font-display text-xl font-bold leading-tight text-stone-900 min-[900px]:text-2xl'
const FOCUS = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700'
/** The site's small "i" and the way back keep their look on a phone, with a finger's width around them (44 px). */
const TOUCH = "max-[899px]:[&_.how-calculated-btn]:relative max-[899px]:[&_.how-calculated-btn]:after:absolute max-[899px]:[&_.how-calculated-btn]:after:-inset-[13px] max-[899px]:[&_.how-calculated-btn]:after:content-['']"
const QUOTES_FIRST = 12
const QUOTES_MOST = 60

const KEYWORDS = 'We match words in the captions of each comment to a fixed list, so a few matches can be wrong. One speaker can count in more than one row.'

/** What people bring up, for data centers: the picture with its meetings beside it, or the list on a narrow screen. */
function Subjects({ m, state, townId }: { m: DataCenterCommentMetrics; state: string | null; townId: string | null }) {
  const wide = useMediaQuery('(min-width: 1100px)')
  const [picked, setPicked] = useState<string | null>(null)
  const enough = m.meetings >= SHARE_FLOOR
  const picture = wide && enough
  const key = picked ?? m.concerns[0]?.key ?? null
  const chart = (
    <ChartFrame
      className="mt-2"
      title={<>{concernsTitle(m)}{' '}<HowCalculated caption={{ basis: KEYWORDS }} /></>}
      titleAs="h3"
      titleClassName="!font-sans !text-[15px]"
      legend={[{ key: 'speakers', label: picture ? 'The bigger the circle, the more speakers raised it. Press one to list its meetings.' : `Speakers who raised it. Press one to list its meetings.`, color: SAY_TEAL, shape: picture ? 'ring' : 'square' }]}
      legendClassName="!text-[13px]"
      legendFirst
    >
      <div className="mt-2">{picture ? <SayPicture items={m.concerns} picked={key} onPick={setPicked} /> : <SayBars kind="concern" items={m.concerns} state={state} townId={townId} bars={enough} first={6} more="subjects" />}</div>
    </ChartFrame>
  )
  return (
    // The second column is the picture's meetings. The list alone has the whole width, with no empty side.
    <div className={`grid items-start gap-4 ${picture ? 'min-[1100px]:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]' : ''}`}>
      <section className={CARD} data-testid="wps-concerns" aria-labelledby="wps-concerns-h">
        <h2 id="wps-concerns-h" className={H2}>What people bring up</h2>
        {chart}
      </section>
      {picture && key && (
        <section className={CARD} aria-label="Meetings where it came up" aria-live="polite">
          <h2 className={H2}>Hear it at a meeting</h2>
          <div className="mt-2"><SayMeetings kind="concern" itemKey={key} state={state} townId={townId} /></div>
        </section>
      )}
    </div>
  )
}

/** Every state, or one, and the town the page is on. */
const TOWN_CHOICE = 'town'
function PlacePicker({ s }: { s: SayScope }) {
  const navigate = useNavigate()
  return (
    <label className="flex flex-none items-center gap-2 text-sm font-semibold text-stone-800">
      Place
      <select
        data-testid="wps-place"
        value={s.town ? TOWN_CHOICE : (s.state ?? '')}
        onChange={(e) => navigate(sayHref(s.topic.slug, e.target.value || null))}
        className={`min-h-[44px] rounded-lg border border-stone-400 bg-white px-3 text-base font-normal text-stone-900 ${FOCUS}`}
      >
        <option value="">Every state</option>
        {s.town && <option value={TOWN_CHOICE}>{placeWords(s)}</option>}
        {STATE_CHOICES.map((o) => <option key={o.code} value={o.code}>{o.name}</option>)}
      </select>
    </label>
  )
}

function Body({ s }: { s: SayScope }) {
  const dc = s.topic.slug === DATA_CENTERS
  const subject = s.topic.label.toLowerCase()
  // What the reader opened belongs to one topic and place, and closes with it. The parts are keyed by it one by one, never the
  // whole body: that would take the keyboard off the place list the moment a state is chosen.
  const townId = s.town?.id ?? null
  const place = townId ?? s.state ?? ''
  const where = placeWords(s)
  const at = `${s.topic.slug}-${place}`
  const [moreAt, setMoreAt] = useState<string | null>(null)
  const limit = moreAt === at ? QUOTES_MOST : QUOTES_FIRST
  const metrics = useQuery({ ...commentMetricsQuery(s.state, townId), enabled: dc })
  // The Maps page's own request and key for the same topic and place, so both print one answer. The map has no towns.
  const reads = useQuery<TopicSides>({
    queryKey: townId ? ['topic-town-sides', s.topic.slug, townId] : ['meeting-topic-reads', s.topic.slug, s.state ?? '', ''],
    queryFn: () => (townId ? fetchTopicTownSides(s.topic.slug, townId) : fetchQuestionReadings(s.topic.slug, { state: s.state, question: null, window: 'all' })),
    staleTime: STALE,
    retry: 1,
  })
  const quotes = useQuery({
    queryKey: ['say-quotes', s.topic.slug, place, limit],
    queryFn: () => fetchTopicQuotes({ topic: s.topic.slug, state: s.state, townId, limit }),
    // The first quotes stay while more of the same are fetched; never another topic's or place's under this one's name.
    placeholderData: (old, q) => (q?.queryKey[1] === s.topic.slug && q.queryKey[2] === place ? old : undefined),
    staleTime: STALE,
    retry: 1,
  })
  const counted = dc ? metrics : reads
  const c = sayCounts(s.topic.slug, metrics.data, reads.data)
  const m = dc ? metrics.data : undefined
  const questions = quotes.data?.questions ?? []
  // The governments the count was made of, as the count's own answer names them.
  const governments = dc ? metrics.data?.town : reads.data && 'town' in reads.data ? reads.data.town : null
  const covers = governments ? governmentsWords(governments) : ''
  const countyNote = governments ? cityCountyNote(governments) : null
  // A line of its own on a phone, clear of the info button before it.
  const wider = s.town && <Link to={sayHref(s.topic.slug, s.state)} className="flex min-h-[44px] w-fit items-center font-semibold text-teal-800 underline min-[900px]:inline-flex min-[900px]:min-h-0">See all of {s.stateName}</Link>

  return (
    <>
      <div className="mt-4 flex flex-col gap-3 min-[900px]:flex-row min-[900px]:items-end min-[900px]:justify-between">
      <div className="min-h-[56px] min-w-0" data-testid="wps-counts">
        <p className="m-0 text-sm font-semibold text-teal-900" data-testid="wps-scope">{scopeLabel(s)}</p>
        {counted.isPending ? (
          <PanelSkeleton what="the counts" minHeight={34} lines={0} />
        ) : counted.isError ? (
          <LoadError what="the counts" onRetry={() => void counted.refetch()} />
        ) : c ? (
          <>
            <p className="m-0 text-lg leading-snug text-stone-800">
              <strong>{c.parts[0]![0]}</strong> {c.parts[0]![1]} at <strong>{c.parts[1]![0]}</strong> {c.parts[1]![1]} of <strong>{c.parts[2]![0]}</strong> {c.parts[2]![1]}
              {dc && ` in ${m!.year}`}. <HowCalculated caption={{ basis: c.how }} />
            </p>
            {c.note && <p className="m-0 mt-0.5 text-sm text-stone-700">{c.note}</p>}
          </>
        ) : (
          <p className="m-0 text-base text-stone-800">{noneLine(s, m, reads.data)}</p>
        )}
        {s.town && <p className="m-0 mt-1 text-sm text-stone-700" data-testid="wps-town-note">{covers && <>This page covers {covers}. {countyNote && <><HowCalculated caption={{ basis: countyNote }} />{' '}</>}</>}{wider}</p>}
        {s.city && !s.town && <p className="m-0 mt-1 text-sm text-stone-700" data-testid="wps-town-note">We have no record of {s.city}, so this page shows all of {s.stateName}.</p>}
      </div>
      <PlacePicker s={s} />
      </div>

      <div className="mt-4 space-y-4">
        {dc && metrics.isPending && <PanelSkeleton what="what people bring up" minHeight={420} />}
        {m && m.concerns.length > 0 && <Subjects key={at} m={m} state={s.state} townId={townId} />}

        <div className="grid items-start gap-4 min-[1100px]:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] min-[1100px]:grid-rows-[auto_1fr]">
          <section className={`${CARD} min-[1100px]:col-start-2 min-[1100px]:row-start-1`} data-testid="wps-sides" aria-labelledby="wps-sides-h">
            <h2 id="wps-sides-h" className={H2}>Which side speakers took</h2>
            {reads.isPending ? <PanelSkeleton what="the meetings" minHeight={300} /> : reads.isError ? <LoadError what="the meetings" onRetry={() => void reads.refetch()} /> : <SaySides key={at} d={reads.data} subject={subject} topIsYear={m?.year ?? null} />}
          </section>

          <section className={`${CARD} min-[1100px]:col-start-1 min-[1100px]:row-span-2 min-[1100px]:row-start-1`} data-testid="wps-quotes" aria-labelledby="wps-quotes-h">
            <h2 id="wps-quotes-h" className={H2}>In their own words</h2>
            <p className="m-0 mt-1 text-sm text-stone-700">Public speakers at public meetings, newest first. AI sorted them by side. Speakers aren’t named, and a picture is from the meeting, not of the speaker. Captions can mishear, so check the recording.</p>
            {quotes.isPending ? (
              <PanelSkeleton what="the quotes" minHeight={500} />
            ) : quotes.isError ? (
              <LoadError what="the quotes" onRetry={() => void quotes.refetch()} />
            ) : questions.length > 0 ? (
              <SayQuotes key={at} questions={questions} onMore={() => setMoreAt(at)} />
            ) : (
              <p className="m-0 mt-3 text-sm text-stone-800" data-testid="wps-quotes-none">
                We don’t have a quote we can show on {subject} {where ? `in ${where} ` : ''}yet.{' '}
                {wider || s.state && <Link to={sayHref(s.topic.slug)} className="font-semibold text-teal-800 underline">See every state</Link>}
              </p>
            )}
          </section>

          {m && m.companies.length > 0 && (
            <section className={`${CARD} min-[1100px]:col-start-2`} data-testid="wps-companies" aria-labelledby="wps-companies-h">
              <h2 id="wps-companies-h" className={H2}>Companies they name</h2>
              <ChartFrame
                className="mt-2"
                title={<>{companiesTitle(m)}{' '}<HowCalculated caption={{ basis: `${KEYWORDS} Some who say “Facebook” only mean a post they saw there.` }} /></>}
                titleAs="h3"
                titleClassName="!font-sans !text-[15px]"
                legend={[{ key: 'speakers', label: 'Speakers who named it. Press one to list its meetings.', color: SAY_TEAL }]}
                legendClassName="!text-[13px]"
                legendFirst
              >
                <div className="mt-1"><SayBars key={at} kind="company" items={m.companies} state={s.state} townId={townId} bars={m.meetings >= SHARE_FLOOR} first={6} more="companies" /></div>
              </ChartFrame>
            </section>
          )}
          {!dc && (
            <section className={`${CARD} min-[1100px]:col-start-2`} data-testid="wps-concerns" aria-labelledby="wps-concerns-h">
              <h2 id="wps-concerns-h" className={H2}>What people bring up</h2>
              <p className="m-0 mt-2 text-sm text-stone-800">
                We haven’t sorted what people bring up on this topic yet. So far we have for <Link to={sayHref(DATA_CENTERS, s.state, s.city, s.townId)} className="font-semibold text-teal-800 underline">data centers</Link>.
              </p>
            </section>
          )}
        </div>
      </div>
    </>
  )
}

export default function WhatPeopleSay() {
  const [sp] = useSearchParams()
  const asked = sayScope(sp)
  // The town's record, under the key Home reads it by. Nothing is counted until it is read: a state's numbers never stand in.
  const place = useQuery({
    queryKey: asked.townId ? ['place', 'by-id', asked.townId] : ['place', 'by-name', asked.state, asked.city],
    queryFn: () => fetchPlace(asked.townId ? { jurisdictionId: asked.townId } : { state: asked.state!, city: asked.city! }),
    enabled: asked.city !== null,
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const s = atTown(asked, place.data)
  // On a phone the topics are one row that scrolls sideways: bring the picked one into it, and leave the page where it is.
  const row = useRef<HTMLElement>(null)
  useEffect(() => {
    const on = row.current?.querySelector<HTMLElement>('[aria-current]')
    if (row.current && on) row.current.scrollLeft += on.getBoundingClientRect().left - row.current.getBoundingClientRect().left - 16
  }, [s.topic.slug])
  return (
    <div data-testid="what-people-say" className={`mx-auto w-full max-w-[1240px] px-4 pb-12 pt-1 min-[900px]:px-6 min-[900px]:pt-6 ${TOUCH}`}>
      <PageBreadcrumb className="mb-0 text-sm text-stone-600 max-[899px]:[&_a]:inline-flex max-[899px]:[&_a]:min-h-[44px] max-[899px]:[&_a]:items-center min-[900px]:mb-3" items={[{ label: 'Home', to: '/' }, { label: 'What people are talking about' }]} />
      <h1 className="m-0 font-display text-3xl font-bold leading-tight text-stone-900 min-[900px]:text-4xl">What people are talking about</h1>

      <nav ref={row} aria-label="Topic" data-testid="wps-topic" className="-mx-4 mt-4 overflow-x-auto px-4 min-[900px]:mx-0 min-[900px]:px-0">
        <ul className="m-0 flex w-max list-none gap-2 p-0 py-1 min-[900px]:w-auto min-[900px]:flex-wrap">
          {SAY_TOPICS.map((t) => {
            const on = t.slug === s.topic.slug
            return (
              <li key={t.slug}>
                <Link
                  to={sayHref(t.slug, asked.state, asked.city, asked.townId)}
                  aria-current={on ? 'page' : undefined}
                  className={`inline-flex min-h-[44px] items-center whitespace-nowrap rounded-full border px-3.5 text-sm font-semibold no-underline ${FOCUS} ${on ? 'border-teal-700 bg-teal-700 text-white' : 'border-stone-300 bg-white text-stone-800 hover:bg-teal-50'}`}
                >
                  {t.label}
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>

      {asked.city && place.isPending ? (
        <PanelSkeleton what={`what we have on ${asked.city}`} minHeight={600} />
      ) : asked.city && place.isError ? (
        <LoadError what={`what we have on ${asked.city}`} onRetry={() => void place.refetch()} />
      ) : (
        <Body s={s} />
      )}
      <NeutralLineNote className="mt-6 text-sm text-stone-700" />
    </div>
  )
}
