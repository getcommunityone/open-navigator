import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { fetchAlprCameraStates } from '../../api/alprCameras'
import { fetchDataCenterSites } from '../../api/dataCenters'
import { useNews } from '../../hooks/useNews'
import { fetchTopicBallotMeasures } from '../../api/topicBallotMeasures'
import { ballotCardLine, newsCardLine, newsNotTracked, locationKind, locationCardLine } from '../../utils/homeSignals'
import { useTopicUpcoming } from '../../hooks/useTopicUpcoming'
import { useTopicOutcomes } from '../../hooks/useTopicOutcomes'
import { upcomingCardLine } from '../../utils/topicUpcoming'
import { outcomeCardHref, rowIsLink, pastBills, pastMeasures, upcomingMeasures, kpiRowReading, NOT_TRACKED, BALLOT_NEEDS_STATE, ballotNeedsState, type OutcomeCard } from '../../utils/homeOutcomes'
import { CalendarClock, Cctv, Building2, Gavel, Newspaper, ScrollText, Vote, type LucideIcon } from 'lucide-react'
import { HOME_CARD_QUERY } from '../../utils/homeWindow'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { useHoverPlace } from './homePlaceHover'
import { useScrollEdges } from '../../hooks/useScrollEdges'
import { useLoadTimeout } from '../../hooks/useLoadTimeout'
import '../loading/loading.css'
import './HomeOutcomesScroller.css'

interface Props {
  /** The story the home card shows (?story=, data centers by default). */
  topic: string
  /** The topic in words ("data centers"). */
  subject: string
  stateCode: string | null
  /** Only for a story drawn at city grain (the Data Center Story); topic stories are by state. */
  city: string | null
  /** The scope label in effect, the same words as the story card above. */
  label: string
  /** Whether the story is the Data Center Story (its screens differ from a topic story's). */
  dataCenterStory: boolean
  /** Stacked in the story card's text column (a wide screen), so each caption finishes; else the sideways strip (#2518). */
  column?: boolean
  /** #3089: the home text column's rows sit three to a line, so the hover card's video under them stays in the first screen. */
  layout?: 'grid'
}

const fmt = (n: number) => n.toLocaleString('en-US')

/** #3687: a number on its way is the loading kit's inline bar, drawn on the number's own span (loading.css). */
const pendingNum = (c: OutcomeCard) => (c.pending ? { 'aria-busy': true, 'data-ld-inline': '', 'data-loading': '' } : {})

/** #2594: the locations row turns on the home map's own locations layer (`?layer=sites` or `cameras`, which the map reads). */
function useShowLocations() {
  const [, setSp] = useSearchParams()
  return (kind: 'sites' | 'cameras' = 'sites') =>
    setSp(
      (prev) => {
        const next = new URLSearchParams(prev)
        next.set('layer', kind)
        return next
      },
      { replace: true },
    )
}

// #2633: a card whose source was never built for the topic says so (the words live with the row readings, #3497).
export { NOT_TRACKED }

/**
 * The home page's strip from the story to what happens next (#1302): Coming up first (where a reader can still act), then
 * what local bodies did (#1314), the state bills still open, then statewide ballot measures, news and (for
 * cameras and data centers) listed locations (#2484). Each card is one real number and one line, and opens that screen of
 * the story at the same place (?state=&city= read from the home page, never changed here). Below the hero map, above
 * Browse topics; a sideways scroll on a phone.
 */
function useHomeKpiCards({ topic, subject, stateCode: pageState, city: pageCity, label: pageLabel, dataCenterStory }: Props) {
  // #3068: one card, one place. The state (or nation) the page is on, or the place under the pointer: a state on the national
  // map reads its own figures; on a county every row is "—" (never the state's figure).
  const pointed = useHoverPlace()
  const [settledState, setSettledState] = useState<string | null>(null)
  const pointedState = !pageState && pointed?.kind === 'state' ? pointed.code : null
  // A sweep across the map must not ask for every state it crosses: the figures follow once the pointer rests (250 ms).
  useEffect(() => {
    if (!pointedState) return setSettledState(null)
    const t = setTimeout(() => setSettledState(pointedState), 250)
    return () => clearTimeout(t)
  }, [pointedState])
  const hoverState = pointedState && settledState === pointedState ? pointedState : null
  const stateCode = hoverState ?? pageState
  const city = hoverState ? null : pageCity
  const county = pageState && pointed?.kind === 'county' ? pointed : null
  const label = county ? county.name : hoverState ? (STATE_CODE_TO_NAME[hoverState] ?? hoverState) : pageLabel
  const upcoming = useTopicUpcoming(topic, stateCode, city)
  // What local bodies did (#1314), from the chain's counts.
  const outcomes = useTopicOutcomes(topic, stateCode, city)
  const acted = outcomes.data?.steps.actions
  // News, statewide ballot measures and locations (#2484): each its own read, each with its own loading and error.
  const news = useNews(topic, stateCode, dataCenterStory ? city : null, 5)
  const ballot = useQuery({
    // The same cache entry as the story screen's panel (useTopicBallotMeasures).
    queryKey: ['topic-ballot-measures', topic, stateCode ?? ''],
    queryFn: () => fetchTopicBallotMeasures(topic, stateCode, 20),
    staleTime: 10 * 60_000,
    enabled: !!stateCode,
    ...HOME_CARD_QUERY,
  })
  const kind = locationKind(topic)
  const cameras = useQuery({
    queryKey: ['alpr-camera-states'],
    queryFn: fetchAlprCameraStates,
    staleTime: 10 * 60_000,
    enabled: kind === 'cameras',
    ...HOME_CARD_QUERY,
  })
  const sites = useQuery({
    queryKey: ['data-center-sites-count', stateCode ?? ''],
    queryFn: () => fetchDataCenterSites({ state: stateCode ?? undefined, limit: 1 }),
    staleTime: 10 * 60_000,
    enabled: kind === 'sites',
    ...HOME_CARD_QUERY,
  })
  const anyPending =
    !county &&
    (upcoming.isPending ||
      outcomes.isPending ||
      (Boolean(stateCode) && ballot.isPending) ||
      news.isPending ||
      (kind === 'cameras' && cameras.isPending) ||
      (kind === 'sites' && sites.isPending))
  const loadTimeout = useLoadTimeout(anyPending)
  const upcomingFailed = upcoming.isError || (upcoming.isPending && loadTimeout.timedOut)
  const outcomesFailed = outcomes.isError || (outcomes.isPending && loadTimeout.timedOut)
  const ballotFailed = Boolean(stateCode) && (ballot.isError || (ballot.isPending && loadTimeout.timedOut))
  const newsFailed = news.isError || (news.isPending && loadTimeout.timedOut)
  const camerasFailed = kind === 'cameras' && (cameras.isError || (cameras.isPending && loadTimeout.timedOut))
  const sitesFailed = kind === 'sites' && (sites.isError || (sites.isPending && loadTimeout.timedOut))
  const u = upcoming.data
  // The topic isn't in topic_upcoming at all: say so, never a 0 that claims we checked (#2659).
  const upcomingOff = !upcoming.isPending && !upcoming.isError && u?.available === false
  // #2633: each outcomes step reports `available: false` when the topic has no row in its mart (never built for it).
  const billsStep = outcomes.data?.steps.bills
  const billsOff = billsStep ? !billsStep.available : upcomingOff
  const actedOff = !outcomes.isPending && !outcomes.isError && acted?.available === false
  const bills = u?.pending_bills.total ?? null
  const scope = { stateCode, city: dataCenterStory ? city : null }
  // #3316: the split by status, from what the API already serves (outcomes' bill statuses, the ballot measures' counts).
  const billsDone = pastBills(billsStep?.available ? billsStep.by_status : null)
  const ballotAhead = upcomingMeasures(ballot.data?.counts)
  const ballotDone = pastMeasures(ballot.data?.counts)

  const cards: OutcomeCard[] = [
    {
      key: 'upcoming',
      eyebrow: 'Coming up',
      value: upcoming.isPending || upcomingFailed || upcomingOff ? null : (u?.total ?? 0),
      pending: upcoming.isPending && !upcomingFailed,
      line: upcoming.isPending && !upcomingFailed
        ? ''
        : upcomingFailed
          ? 'Could not be loaded right now. Try again below.'
          : upcomingOff
            ? NOT_TRACKED
            : upcomingCardLine(u, label),
      screen: 'upcoming',
      lead: true,
      group: 'next',
    },
    {
      key: 'votes',
      eyebrow: 'Votes',
      value: outcomes.isPending || outcomesFailed || !acted?.available ? null : acted.count,
      pending: outcomes.isPending && !outcomesFailed,
      line: outcomes.isPending && !outcomesFailed
        ? ''
        : actedOff
          ? NOT_TRACKED
          : outcomesFailed || !acted?.available
          ? 'Could not be loaded right now. Try again below.'
          : acted.count === 0
            ? 'No recorded votes or delays yet.'
            : `Meetings where a council or board acted on ${subject}.`,
      screen: 'votes',
      group: 'past',
    },
    {
      key: 'bills',
      eyebrow: 'State bills pending',
      value: upcoming.isPending || upcomingFailed || billsOff ? null : (bills ?? 0),
      pending: upcoming.isPending && !upcomingFailed,
      line: upcoming.isPending && !upcomingFailed
        ? ''
        : upcomingFailed
          ? 'Could not be loaded right now. Try again below.'
          : billsOff
            ? NOT_TRACKED
            : (bills ?? 0) === 0
            ? `No open state bill${stateCode ? ` in ${u?.state ?? stateCode}` : ''} yet.`
            : `Still open in the legislature${stateCode ? ` (${u?.state ?? stateCode})` : ''}.`,
      screen: 'bills',
      group: 'next',
    },
    {
      // #3316: bills that are over (passed or failed) sit in the block above; "—" when the status counts aren't served.
      key: 'bills-past',
      eyebrow: 'State bills passed \u00b7 failed',
      value: billsDone.value,
      display: billsDone.display ?? undefined,
      passed: billsDone.passed,
      failed: billsDone.failed,
      pending: outcomes.isPending && !outcomesFailed,
      line: outcomes.isPending && !outcomesFailed
        ? ''
        : outcomesFailed
          ? 'Could not be loaded right now. Try again below.'
          : billsStep && !billsStep.available
            ? NOT_TRACKED
            : billsDone.value == null
              ? 'Bill status is not available here yet.'
              : `State bills that passed or failed${stateCode ? ` in ${u?.state ?? stateCode}` : ''}.`,
      screen: 'bills',
      group: 'past',
    },
    {
      key: 'ballot',
      eyebrow: 'Ballot measures ahead',
      value: !stateCode || ballot.isPending || ballotFailed || !ballot.data?.available ? null : ballotAhead,
      pending: Boolean(stateCode) && ballot.isPending && !ballotFailed,
      line: !stateCode
        ? BALLOT_NEEDS_STATE
        : ballot.isPending && !ballotFailed
          ? ''
          : ballotFailed
            ? 'Could not be loaded right now. Try again below.'
            : !ballot.data?.available
              ? NOT_TRACKED
              : ballot.data.total <= 0
                ? ballotCardLine(ballot.data, subject, label)
                : ballotAhead == null
                  ? 'Election dates are not available here yet.'
                  : ballotAhead === 0
                    ? 'None still ahead; the ones already decided are listed above.'
                    : `${fmt(ballotAhead)} on the ballot next.`,
      screen: 'ballot',
      group: 'next',
    },
    {
      // #3316: measures already decided, with their result.
      key: 'ballot-past',
      eyebrow: 'Past ballot measures',
      value: !stateCode || ballot.isPending || ballotFailed || !ballot.data?.available ? null : ballotDone.value,
      display: !stateCode || ballot.isPending || ballotFailed || !ballot.data?.available ? undefined : (ballotDone.display ?? undefined),
      passed: ballotDone.passed,
      failed: ballotDone.failed,
      pending: Boolean(stateCode) && ballot.isPending && !ballotFailed,
      line: !stateCode
        ? BALLOT_NEEDS_STATE
        : ballot.isPending && !ballotFailed
          ? ''
          : ballotFailed
            ? 'Could not be loaded right now. Try again below.'
            : !ballot.data?.available
              ? NOT_TRACKED
              : ballotDone.value == null
                ? 'Results are not available here yet.'
                : `Passed \u00b7 failed${ballotDone.notLoaded ? `; ${ballotDone.notLoaded} with no result loaded yet` : ''}.`,
      screen: 'ballot',
      group: 'past',
    },
    {
      key: 'news',
      eyebrow: 'News',
      // #2674: a topic news isn't tagged for shows no number, not a 0 that reads as "no news exists".
      value: news.isPending || newsFailed || newsNotTracked(news.data) ? null : news.data.total,
      pending: news.isPending && !newsFailed,
      line: news.isPending && !newsFailed ? '' : newsFailed ? 'Could not be loaded right now. Try again below.' : newsCardLine(news.data, subject, label),
      screen: 'news',
      group: 'past',
    },
  ]

  if (kind) {
    const q = kind === 'cameras' ? cameras : sites
    const qFailed = kind === 'cameras' ? camerasFailed : sitesFailed
    const eyebrow = kind === 'cameras' ? 'Cameras' : 'Data center sites'
    let value: number | null = null
    let line = ''
    if (q.isPending && !qFailed) line = ''
    else if (qFailed) line = 'Could not be loaded right now. Try again below.'
    else {
      const r = kind === 'cameras' ? locationCardLine('cameras', cameras.data, stateCode, city, label) : locationCardLine('sites', sites.data, stateCode, city, label)
      value = r.value
      line = r.line
    }
    cards.push({ key: 'locations', eyebrow, value, pending: q.isPending && !qFailed, line, screen: 'locations', group: 'past' })
  }

  // A county: the rows have no county figure (its meetings are the count at the top of the panel, #3107).
  if (county) {
    const none = 'Not available for a single county.'
    for (const c of cards) {
      c.value = null
      c.display = undefined
      c.pending = false
      c.line = none
      c.plain = true
    }
  }

  const failed = upcomingFailed || outcomesFailed || ballotFailed || newsFailed || camerasFailed || sitesFailed
  const retryFailed = () => {
    loadTimeout.reset()
    if (upcomingFailed) void upcoming.refetch()
    if (outcomesFailed) void outcomes.refetch()
    if (ballotFailed) void ballot.refetch()
    if (newsFailed) void news.refetch()
    if (camerasFailed) void cameras.refetch()
    if (sitesFailed) void sites.refetch()
  }

  const next = cards.filter((c) => c.group === 'next')
  const past = cards.filter((c) => c.group === 'past')
  return { cards: [...next, ...past], next, past, failed: failed && !county, retryFailed, scope, label }
}

export default function HomeOutcomesScroller(props: Props) {
  const { topic } = props
  const { next, past, failed, retryFailed, scope, label } = useHomeKpiCards(props)
  const showLocations = useShowLocations()
  // #4568: on a phone each row scrolls sideways; the cut-off edge fades so the next card reads as "more this way".
  const nextRow = useRef<HTMLOListElement>(null)
  const pastRow = useRef<HTMLOListElement>(null)
  useScrollEdges(nextRow)
  useScrollEdges(pastRow)
  const renderCard = (c: OutcomeCard) => {
    const body = (
      <>
        <span className="home-outcome-eyebrow">{c.eyebrow}</span>
        {/* #3687: still loading is a bar (the span stays empty); "—" means there is no number. */}
        <span className="home-outcome-num" {...pendingNum(c)}>
          {c.pending || ballotNeedsState(c) ? '' : c.value == null ? '\u2014' : (c.display ?? fmt(c.value))}
        </span>
        <span className="home-outcome-line">{c.line}</span>
      </>
    )
    const cls = `home-outcome${c.lead ? ' is-lead' : ''}`
    const href = rowIsLink(c) ? outcomeCardHref(topic, scope, c.screen) : null
    return (
      <li key={c.key}>
        {rowIsLink(c) && c.screen === 'locations' ? (
          <button type="button" className={`${cls} home-outcome-btn`} onClick={() => showLocations(locationKind(topic) === 'cameras' ? 'cameras' : 'sites')}>
            {body}
          </button>
        ) : href ? (
          <Link to={href} className={cls}>
            {body}
          </Link>
        ) : (
          <div className={`${cls} is-plain`}>{body}</div>
        )}
      </li>
    )
  }
  return (
    <section className={`home-outcomes${props.column ? ' is-column' : ''}`} aria-labelledby="home-outcomes-h">
      <p id="home-outcomes-h" className="home-outcomes-h">
        What happens next · <span className="home-outcomes-scope">{label}</span>
      </p>
      <ol ref={nextRow} className="home-outcomes-list">{next.map(renderCard)}</ol>
      {/* #3316: what already happened sits in its own group; only what is still ahead is "What happens next". */}
      <p className="home-outcomes-h">
        So far · <span className="home-outcomes-scope">{label}</span>
      </p>
      <ol ref={pastRow} className="home-outcomes-list">{past.map(renderCard)}</ol>
      {failed && (
        <p className="home-outcomes-h" role="alert">
          Some of these could not be loaded.{' '}
          <button type="button" onClick={retryFailed} style={{ textDecoration: 'underline', fontWeight: 600, background: 'none', border: 0, cursor: 'pointer', font: 'inherit', color: 'inherit' }}>
            Try again
          </button>
        </p>
      )}
    </section>
  )
}

/**
 * The same cards as compact rows (a big number and a label each; the sentence is the row's tooltip, #2505), for the drilled map's right-hand place card
 * (#2484, owner: the strip under the map is much harder to see than the card on the right). Same reads, same loading,
 * empty and error words as the strip; each row opens its screen of the story at the same place.
 */
/** #3481: one subtle icon per row, in the rows' own grey. */
const ROW_ICONS: Record<string, LucideIcon> = {
  upcoming: CalendarClock,
  votes: Gavel,
  bills: ScrollText,
  'bills-past': ScrollText,
  ballot: Vote,
  'ballot-past': Vote,
  news: Newspaper,
  locations: Building2,
}

export function HomeKpiRows(props: Props) {
  const { next, past, failed, retryFailed, scope, label } = useHomeKpiCards(props)
  const showLocations = useShowLocations()
  const renderRow = (c: OutcomeCard) => {
    // #3481: an icon, the number and the phrase it starts ("36 votes"); the full sentence stays in the row's tooltip.
    const reading = kpiRowReading(c)
    const Icon = c.key === 'locations' && c.eyebrow === 'Cameras' ? Cctv : (ROW_ICONS[c.key] ?? ScrollText)
    const body = (
      <>
        <Icon aria-hidden="true" className="home-kpi-icon" strokeWidth={1.75} />
        <span className="home-kpi-num" {...pendingNum(c)}>{c.pending ? '' : reading.num}</span>
        <span className="home-kpi-text">
          <span className="home-kpi-eyebrow">{reading.label}</span>
        </span>
      </>
    )
    const href = rowIsLink(c) ? outcomeCardHref(props.topic, scope, c.screen) : null
    // #2594: the sites row switches the map beside it to its locations layer (no page change); a 0 or "—" row is plain text.
    if (rowIsLink(c) && c.screen === 'locations')
      return (
        <button key={c.key} type="button" className="home-kpi-row home-kpi-btn" data-kpi-eyebrow={c.eyebrow} title={c.line || undefined} onClick={() => showLocations(locationKind(props.topic) === 'cameras' ? 'cameras' : 'sites')}>
          {body}
        </button>
      )
    return href ? (
      <Link key={c.key} to={href} className="home-kpi-row" data-kpi-eyebrow={c.eyebrow} title={c.line || undefined}>
        {body}
      </Link>
    ) : (
      <div key={c.key} className="home-kpi-row is-plain" data-kpi-eyebrow={c.eyebrow} title={c.line || undefined}>
        {body}
      </div>
    )
  }
  return (
    <div className={`home-kpi-rows${props.layout === 'grid' ? ' is-grid' : ''}`} data-home-kpis="" aria-label={`So far and what happens next, ${label}`}>
      {/* #3316: what already happened first (directly under the meeting counts), then only what is still ahead. #3497: in the
          left column (grid) the two groups sit side by side, So far on the left, each under its own heading. */}
      <div className="home-kpi-group" data-kpi-group-col="past">
        <p className="home-kpi-whose" data-kpi-group="past" data-kpi-whose="">
          So far · {label}
        </p>
        {past.map(renderRow)}
      </div>
      {/* #3068: the rows are the place the heading names: the state (or nation) at rest, the pointed-at county or state otherwise. */}
      <div className="home-kpi-group" data-kpi-group-col="next">
        <p className="home-kpi-whose" data-kpi-group="next" data-kpi-whose="">
          What happens next · {label}
        </p>
        {next.map(renderRow)}
      </div>
      {failed && (
        <button type="button" className="home-kpi-retry" onClick={retryFailed}>
          Some could not be loaded. Try again
        </button>
      )}
    </div>
  )
}
