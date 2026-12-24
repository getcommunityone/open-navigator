import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchAlprCameraStates } from '../../api/alprCameras'
import { fetchCrashStates } from '../../api/deadlyCrashes'
import { fetchTopicLegislation, fetchTopicLocalActions } from '../../api/topicPolicy'
import { fetchTopicStates } from '../../api/topics'
import { STATE_CODES } from '../../lib/usStates'
import { siteHref, type TopicSite } from '../../topicSites/topicSites'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { STATUS_LABEL, actionLabels, shadeStates } from '../../utils/topicPolicy'
import InlineSkeleton from '../loading/InlineSkeleton'

const fmt = (n: number) => n.toLocaleString('en-US')
/** A share is shown only with this many recorded meetings and this many on the topic (CLAUDE.md, "Trends Are Shares"). */
const MIN_RECORDED = 20
const MIN_TOPIC = 3

/** "12% of the 1,240 meetings we have recorded there", or null when there are too few to say. */
export function stateShareLine(meetings: number, recorded: number | null | undefined): string | null {
  if (!recorded || recorded < MIN_RECORDED || meetings < MIN_TOPIC || meetings > recorded) return null
  const pct = (100 * meetings) / recorded
  return `${pct < 1 ? 'Under 1' : Math.round(pct)}% of the ${fmt(recorded)} meetings we have recorded there.`
}

interface Fact {
  id: string
  /** The figure; undefined while it loads, null when we could not load it or hold none. */
  value: string | null | undefined
  label: string
  detail?: string | null
  /** The site page with the records behind it. */
  section?: string | null
}

function FactTile({ fact, href }: { fact: Fact; href: string | null }) {
  const body = (
    <>
      <p className="text-3xl font-bold text-gray-900">
        {fact.value === undefined ? (
          <>
            <span className="sr-only">Loading</span>
            <InlineSkeleton width="4ch" />
          </>
        ) : (
          (fact.value ?? '—')
        )}
      </p>
      <p className="mt-1 text-base font-semibold text-gray-900">{fact.label}</p>
      {fact.value === null ? <p className="mt-1 text-sm text-gray-700">No data available.</p> : fact.detail && <p className="mt-1 text-sm text-gray-700">{fact.detail}</p>}
    </>
  )
  const box = 'block h-full rounded-xl border border-gray-200 bg-white p-5'
  return <li data-fact={fact.id}>{href ? <Link to={href} className={`${box} hover:border-teal-700`}>{body}</Link> : <div className={box}>{body}</div>}</li>
}

/** One state's record on the topic (#5254): each figure is the one its own page shows, from the same request. */
function StateFacts({ site, code, city }: { site: TopicSite; code: string; city: string | null | undefined }) {
  const name = STATE_CODE_TO_NAME[code] ?? code
  const cameras = site.slug === 'license-plate-readers'
  const crashes = site.slug === 'traffic-safety'
  // The story's own query keys, so a figure here and on its page is one answer.
  const statesQ = useQuery({ queryKey: ['topic-story', site.topicId, 'states', 0], queryFn: () => fetchTopicStates(site.topicId, { quotes_per_state: 0 }), staleTime: 5 * 60_000 })
  const billsQ = useQuery({ queryKey: ['topic-legislation', site.slug], queryFn: () => fetchTopicLegislation(site.slug), staleTime: 10 * 60_000, retry: 1 })
  const votesQ = useQuery({ queryKey: ['topic-local-actions', site.slug, code], queryFn: () => fetchTopicLocalActions(site.slug, code), staleTime: 5 * 60_000, retry: 1 })
  const camerasQ = useQuery({ queryKey: ['alpr-camera-states'], queryFn: fetchAlprCameraStates, staleTime: 30 * 60_000, retry: 1, enabled: cameras })
  const crashesQ = useQuery({ queryKey: ['deadly-crashes', 'states'], queryFn: fetchCrashStates, staleTime: 30 * 60_000, retry: 1, enabled: crashes })
  const sectionOf = (screen: string) => site.sections.find((s) => s.screens.includes(screen) && !s.town)?.id ?? null

  const here = statesQ.data?.states.find((s) => s.state_code === code)
  const bills = billsQ.data?.available ? shadeStates(billsQ.data.summary, { sinceYear: null, category: null }).find((s) => s.state_code === code) : undefined
  const votes = votesQ.data?.available ? votesQ.data : undefined
  const words = actionLabels(site.slug)
  const cam = camerasQ.data?.available ? (camerasQ.data.states.find((s) => s.state_code === code)?.cameras ?? 0) : null
  const crash = crashesQ.data?.available ? crashesQ.data : null
  const of = <T,>(q: { isPending: boolean }, v: T | null): T | null | undefined => (q.isPending ? undefined : v)

  const facts: Fact[] = [
    ...(cameras
      ? [{ id: 'cameras', value: of(camerasQ, cam == null ? null : fmt(cam)), label: `cameras on the map in ${name}`, detail: 'Put there by volunteers, so there may be more.', section: sectionOf('overview') }]
      : []),
    ...(crashes
      ? [{ id: 'crashes', value: of(crashesQ, crash && fmt(crash.states.find((s) => s.state_code === code)?.crashes ?? 0)), label: `deadly crashes mapped in ${name}`, detail: crash?.first_year ? `${crash.first_year} to ${crash.last_year}. From the federal record.` : null, section: sectionOf('overview') }]
      : []),
    {
      id: 'meetings',
      value: of(statesQ, statesQ.data ? fmt(here?.meetings ?? 0) : null),
      label: `meetings in ${name} where it came up`,
      detail: here ? stateShareLine(here.meetings, here.recorded_meetings) : null,
      section: cameras || crashes ? null : sectionOf('overview'),
    },
    {
      id: 'votes',
      value: of(votesQ, votes ? fmt(votes.total) : null),
      label: 'meetings where a local body acted on it',
      detail: votes && votes.total > 0 ? `${words.advanced}: ${fmt(votes.totals.advanced)}. ${words.blocked}: ${fmt(votes.totals.blocked)}. Put off: ${fmt(votes.totals.tabled_or_deferred)}. Read from transcripts by AI.` : null,
      section: sectionOf('actions'),
    },
    {
      id: 'bills',
      value: of(billsQ, billsQ.data?.available ? fmt(bills?.bills ?? 0) : null),
      label: `state bills on it in ${name}`,
      detail: bills ? `The furthest any got: ${STATUS_LABEL[bills.status].toLowerCase()}.` : null,
      section: sectionOf('bills'),
    },
  ]
  return (
    <ul className="mt-8 grid gap-4 sm:grid-cols-2" data-testid="topic-site-state">
      {facts.map((f) => (
        <FactTile key={f.id} fact={f} href={f.section ? siteHref(site.slug, f.section, { stateCode: code, city }) : null} />
      ))}
    </ul>
  )
}

/** Every state but the one shown, each opening the same page of the site for that state. */
export function StateLinks({ site, section, except }: { site: TopicSite; section: string; except: string | null | undefined }) {
  return (
    <>
      <h2 className="mt-10 text-xl font-bold text-gray-900">{except ? 'Another state' : 'Choose your state'}</h2>
      <ul className="mt-3 grid grid-cols-2 gap-x-4 sm:grid-cols-3 lg:grid-cols-5" data-testid="topic-site-states">
        {STATE_CODES.filter((c) => c !== except && STATE_CODE_TO_NAME[c]).map((c) => (
          <li key={c}>
            <Link to={siteHref(site.slug, section, { stateCode: c })} className="block py-1.5 text-base text-teal-800 underline underline-offset-2">
              {STATE_CODE_TO_NAME[c]}
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}

/** The state page of a topic site: the state's own record, or the list of states to choose from. */
export default function TopicSiteState({ site, stateCode, city }: { site: TopicSite; stateCode: string | null | undefined; city?: string | null }) {
  const section = site.sections.find((s) => s.extra === 'state')!.id
  return (
    <>
      {stateCode && <StateFacts site={site} code={stateCode} city={city} />}
      <StateLinks site={site} section={section} except={stateCode} />
    </>
  )
}
