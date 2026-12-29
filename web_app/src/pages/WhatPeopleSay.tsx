// "What people are talking about" (#5567): one topic, one place, and what public speakers said there. It brings together what the
// site already serves: the comment counts, the question readings, the quotes. Every word on it comes from the URL's topic and
// state, so what is written always matches what is picked. It never says what a place or the country thinks.
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicQuotes } from '../api/meetingQuotes'
import { fetchQuestionReadings } from '../api/questionReadings'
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
import { companiesTitle, concernsTitle, DATA_CENTERS, sayCounts, sayHref, sayScope, SAY_TEAL, SAY_TOPICS, scopeLabel, SHARE_FLOOR, STATE_CHOICES, type SayScope } from '../components/say/sayWords'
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
function Subjects({ m, state }: { m: DataCenterCommentMetrics; state: string | null }) {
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
      <div className="mt-2">{picture ? <SayPicture items={m.concerns} picked={key} onPick={setPicked} /> : <SayBars kind="concern" items={m.concerns} state={state} bars={enough} first={6} more="subjects" />}</div>
    </ChartFrame>
  )
  return (
    <div className="grid items-start gap-4 min-[1100px]:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
      <section className={CARD} data-testid="wps-concerns" aria-labelledby="wps-concerns-h">
        <h2 id="wps-concerns-h" className={H2}>What people bring up</h2>
        {chart}
      </section>
      {picture && key && (
        <section className={CARD} aria-label="Meetings where it came up" aria-live="polite">
          <h2 className={H2}>Hear it at a meeting</h2>
          <div className="mt-2"><SayMeetings kind="concern" itemKey={key} state={state} /></div>
        </section>
      )}
    </div>
  )
}

/** Every state, or one: the page counts by state. */
function PlacePicker({ s }: { s: SayScope }) {
  const navigate = useNavigate()
  return (
    <label className="flex flex-none items-center gap-2 text-sm font-semibold text-stone-800">
      Place
      <select
        data-testid="wps-place"
        value={s.state ?? ''}
        onChange={(e) => navigate(sayHref(s.topic.slug, e.target.value || null))}
        className={`min-h-[44px] rounded-lg border border-stone-400 bg-white px-3 text-base font-normal text-stone-900 ${FOCUS}`}
      >
        <option value="">Every state</option>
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
  const at = `${s.topic.slug}-${s.state ?? ''}`
  const [moreAt, setMoreAt] = useState<string | null>(null)
  const limit = moreAt === at ? QUOTES_MOST : QUOTES_FIRST
  const metrics = useQuery({ ...commentMetricsQuery(s.state), enabled: dc })
  // The Maps page's own request and key for the same topic and place, so both print one answer.
  const reads = useQuery({
    queryKey: ['meeting-topic-reads', s.topic.slug, s.state ?? '', ''],
    queryFn: () => fetchQuestionReadings(s.topic.slug, { state: s.state, question: null, window: 'all' }),
    staleTime: STALE,
    retry: 1,
  })
  const quotes = useQuery({
    queryKey: ['say-quotes', s.topic.slug, s.state ?? '', limit],
    queryFn: () => fetchTopicQuotes({ topic: s.topic.slug, state: s.state, limit }),
    // The first quotes stay while more of the same are fetched; never another topic's or state's under this one's name.
    placeholderData: (old, q) => (q?.queryKey[1] === s.topic.slug && q.queryKey[2] === (s.state ?? '') ? old : undefined),
    staleTime: STALE,
    retry: 1,
  })
  const counted = dc ? metrics : reads
  const c = sayCounts(s.topic.slug, metrics.data, reads.data)
  const m = dc ? metrics.data : undefined
  const questions = quotes.data?.questions ?? []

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
          <p className="m-0 text-base text-stone-800">We don’t have any speakers on {subject} {s.stateName ? `in ${s.stateName} ` : ''}on record yet.</p>
        )}
        {s.city && <p className="m-0 mt-1 text-sm text-stone-700" data-testid="wps-town-note">This page counts by state, so it shows all of {s.stateName}, not {s.city} alone.</p>}
      </div>
      <PlacePicker s={s} />
      </div>

      <div className="mt-4 space-y-4">
        {dc && metrics.isPending && <PanelSkeleton what="what people bring up" minHeight={420} />}
        {m && m.concerns.length > 0 && <Subjects key={at} m={m} state={s.state} />}

        <div className="grid items-start gap-4 min-[1100px]:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] min-[1100px]:grid-rows-[auto_1fr]">
          <section className={`${CARD} min-[1100px]:col-start-2 min-[1100px]:row-start-1`} data-testid="wps-sides" aria-labelledby="wps-sides-h">
            <h2 id="wps-sides-h" className={H2}>Which side speakers took</h2>
            {reads.isPending ? <PanelSkeleton what="the meetings" minHeight={300} /> : reads.isError ? <LoadError what="the meetings" onRetry={() => void reads.refetch()} /> : <SaySides key={at} d={reads.data} subject={subject} topIsYear={m && m.meetings > 0 ? (m.year ?? null) : null} />}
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
                We don’t have a quote we can show on {subject} {s.stateName ? `in ${s.stateName} ` : ''}yet.{' '}
                {s.state && <Link to={sayHref(s.topic.slug)} className="font-semibold text-teal-800 underline">See every state</Link>}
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
                <div className="mt-1"><SayBars key={at} kind="company" items={m.companies} state={s.state} bars={m.meetings >= SHARE_FLOOR} first={6} more="companies" /></div>
              </ChartFrame>
            </section>
          )}
          {!dc && (
            <section className={`${CARD} min-[1100px]:col-start-2`} data-testid="wps-concerns" aria-labelledby="wps-concerns-h">
              <h2 id="wps-concerns-h" className={H2}>What people bring up</h2>
              <p className="m-0 mt-2 text-sm text-stone-800">
                We haven’t sorted what people bring up on this topic yet. So far we have for <Link to={sayHref(DATA_CENTERS, s.state, s.city)} className="font-semibold text-teal-800 underline">data centers</Link>.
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
  const s = sayScope(sp)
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
                  to={sayHref(t.slug, s.state, s.city)}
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

      <Body s={s} />
      <NeutralLineNote className="mt-6 text-sm text-stone-700" />
    </div>
  )
}
