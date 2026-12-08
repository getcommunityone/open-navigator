import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchTopicCaptionFacts } from '../../api/topics'
import { fetchAlprCameraStates } from '../../api/alprCameras'
import { fetchDataCenterSites } from '../../api/dataCenters'
import { useNews } from '../../hooks/useNews'
import { fetchTopicBallotMeasures } from '../../api/topicBallotMeasures'
import { ballotCardLine, newsCardLine, locationKind, locationCardLine } from '../../utils/homeSignals'
import { useTopicUpcoming } from '../../hooks/useTopicUpcoming'
import { useTopicOutcomes } from '../../hooks/useTopicOutcomes'
import { stepScreen } from '../../utils/topicOutcomes'
import { upcomingCardLine } from '../../utils/topicUpcoming'
import { outcomeCardHref, type OutcomeCard } from '../../utils/homeOutcomes'
import { HOME_CARD_QUERY } from '../../utils/homeWindow'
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
  /** The meeting count the page's scope line already prints (#2518): the Meetings row with that same count is not drawn again. */
  hideMeetingsCount?: number | null
}

const fmt = (n: number) => n.toLocaleString('en-US')

/**
 * The home page's strip from the story to what happens next (#1302): Coming up first (where a reader can still act), then
 * meetings on record, what local bodies did (#1314), the state bills still open, then statewide ballot measures, news and (for
 * cameras and data centers) listed locations (#2484). Each card is one real number and one line, and opens that screen of
 * the story at the same place (?state=&city= read from the home page, never changed here). Below the hero map, above
 * Browse topics; a sideways scroll on a phone.
 */
function useHomeKpiCards({ topic, subject, stateCode, city, label, dataCenterStory, hideMeetingsCount = null }: Props) {
  const upcoming = useTopicUpcoming(topic, stateCode, city)
  const facts = useQuery({
    queryKey: ['caption-facts', topic, stateCode ?? '', city ?? ''],
    queryFn: () => fetchTopicCaptionFacts(topic, stateCode ?? undefined, city),
    staleTime: 5 * 60_000,
    ...HOME_CARD_QUERY,
  })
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
  const u = upcoming.data
  const meetings = facts.data?.meetings ?? null
  const bills = u?.pending_bills.total ?? null
  const scope = { stateCode, city: dataCenterStory ? city : null }

  const cards: OutcomeCard[] = [
    {
      key: 'upcoming',
      eyebrow: 'Coming up',
      value: upcoming.isPending ? null : upcoming.isError ? null : (u?.total ?? 0),
      line: upcoming.isPending ? 'Loading…' : upcoming.isError ? 'Could not be loaded right now. Try again below.' : upcomingCardLine(u, label),
      screen: 'upcoming',
      lead: true,
    },
    {
      key: 'meetings',
      eyebrow: 'Meetings',
      value: facts.isPending || facts.isError ? null : (meetings ?? 0),
      line: facts.isPending
        ? 'Loading…'
        : facts.isError
          ? 'Could not be loaded right now. Try again below.'
          : (meetings ?? 0) === 0
            ? `No recorded meetings on ${subject} yet.`
            : `${meetings === 1 ? 'Meeting' : 'Meetings'} where ${subject} came up.`,
      screen: dataCenterStory ? 'meetings' : 'timeline',
    },
    {
      key: 'votes',
      eyebrow: 'Votes',
      value: outcomes.isPending || outcomes.isError || !acted?.available ? null : acted.count,
      line: outcomes.isPending
        ? 'Loading…'
        : outcomes.isError || !acted?.available
          ? 'Could not be loaded right now. Try again below.'
          : acted.count === 0
            ? 'No recorded votes or delays yet.'
            : `Meetings where a council or board acted on ${subject}.`,
      screen: dataCenterStory ? 'outcomes' : (stepScreen('actions', false) ?? 'outcomes'),
    },
    {
      key: 'bills',
      eyebrow: 'State bills',
      value: upcoming.isPending || upcoming.isError ? null : (bills ?? 0),
      line: upcoming.isPending
        ? 'Loading…'
        : upcoming.isError
          ? 'Could not be loaded right now. Try again below.'
          : (bills ?? 0) === 0
            ? `No open state bill${stateCode ? ` in ${u?.state ?? stateCode}` : ''} yet.`
            : `Still open in the legislature${stateCode ? ` (${u?.state ?? stateCode})` : ''}.`,
      // The Data Center Story lists open bills on its Coming up screen; topic stories have a State bills map.
      screen: dataCenterStory ? 'upcoming' : 'bills',
    },
    {
      key: 'ballot',
      eyebrow: 'Ballot measures',
      value: !stateCode || ballot.isPending || ballot.isError || !ballot.data?.available ? null : ballot.data.total,
      line: !stateCode
        ? 'Statewide measures are by state. Pick a state to see them.'
        : ballot.isPending
          ? 'Loading…'
          : ballot.isError
            ? 'Could not be loaded right now. Try again below.'
            : ballotCardLine(ballot.data, subject, label),
      // Topic stories have a ballot screen; the Data Center Story opens at its overview.
      screen: dataCenterStory ? 'overview' : 'ballot',
    },
    {
      key: 'news',
      eyebrow: 'News',
      value: news.isPending || news.isError ? null : news.data.total,
      line: news.isPending ? 'Loading…' : news.isError ? 'Could not be loaded right now. Try again below.' : newsCardLine(news.data, subject, label),
      screen: 'overview',
    },
  ]

  if (kind) {
    const q = kind === 'cameras' ? cameras : sites
    const eyebrow = kind === 'cameras' ? 'Cameras' : 'Data center sites'
    let value: number | null = null
    let line = ''
    if (q.isPending) line = 'Loading…'
    else if (q.isError) line = 'Could not be loaded right now. Try again below.'
    else {
      const r = kind === 'cameras' ? locationCardLine('cameras', cameras.data, stateCode, city, label) : locationCardLine('sites', sites.data, stateCode, city, label)
      value = r.value
      line = r.line
    }
    cards.push({ key: 'locations', eyebrow, value, line, screen: 'overview' })
  }

  // Nationally the map title already prints the meeting count ("… came up in 2,493 meetings nationwide", #2518), and in a
  // place the scope line may print it: either way the Meetings card is not drawn again.
  {
    const at = cards.findIndex((c) => c.key === 'meetings' && (!stateCode || (hideMeetingsCount != null && c.value === hideMeetingsCount)))
    if (at >= 0) cards.splice(at, 1)
  }

  const failed = upcoming.isError || facts.isError || outcomes.isError || (!!stateCode && ballot.isError) || news.isError || (kind === 'cameras' && cameras.isError) || (kind === 'sites' && sites.isError)
  const retryFailed = () => {
    if (upcoming.isError) void upcoming.refetch()
    if (facts.isError) void facts.refetch()
    if (outcomes.isError) void outcomes.refetch()
    if (stateCode && ballot.isError) void ballot.refetch()
    if (news.isError) void news.refetch()
    if (kind === 'cameras' && cameras.isError) void cameras.refetch()
    if (kind === 'sites' && sites.isError) void sites.refetch()
  }

  return { cards, failed, retryFailed, scope }
}

export default function HomeOutcomesScroller(props: Props) {
  const { topic } = props
  const { cards, failed, retryFailed, scope } = useHomeKpiCards(props)
  return (
    <section className={`home-outcomes${props.column ? ' is-column' : ''}`} aria-labelledby="home-outcomes-h">
      <p id="home-outcomes-h" className="home-outcomes-h">
        What happens next · <span className="home-outcomes-scope">{props.label}</span>
      </p>
      <ol className="home-outcomes-list">
        {cards.map((c) => (
          <li key={c.key}>
            <Link
              to={outcomeCardHref(topic, scope, c.screen)}
              className={`home-outcome${c.lead ? ' is-lead' : ''}`}
            >
              <span className="home-outcome-eyebrow">{c.eyebrow}</span>
              <span className="home-outcome-num" aria-busy={c.value == null || undefined}>
                {c.value == null ? '—' : fmt(c.value)}
              </span>
              <span className="home-outcome-line">{c.line}</span>
            </Link>
          </li>
        ))}
      </ol>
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
export function HomeKpiRows(props: Props) {
  const { cards, failed, retryFailed, scope } = useHomeKpiCards(props)
  return (
    <div className="home-kpi-rows" data-home-kpis="" aria-label={`What happens next, ${props.label}`}>
      {cards.map((c) => (
        <Link key={c.key} to={outcomeCardHref(props.topic, scope, c.screen)} className="home-kpi-row" title={c.line}>
          <span className="home-kpi-num" aria-busy={c.value == null || undefined}>{c.value == null ? '—' : fmt(c.value)}</span>
          <span className="home-kpi-text">
            <span className="home-kpi-eyebrow">{c.eyebrow}</span>
          </span>
        </Link>
      ))}
      {failed && (
        <button type="button" className="home-kpi-retry" onClick={retryFailed}>
          Some could not be loaded. Try again
        </button>
      )}
    </div>
  )
}
