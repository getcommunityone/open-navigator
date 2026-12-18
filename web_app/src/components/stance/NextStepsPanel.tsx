import { NewsletterSignupByName } from '../NewsletterSignup'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchRecordedCoverage } from '../../api/sitesTimeline'
import { useTopicOrganizations } from '../../hooks/useTopicOrganizations'
import { useTopicUpcoming } from '../../hooks/useTopicUpcoming'
import MeetingActions from '../actions/MeetingActions'
import AskCity from '../actions/AskCity'
import OfficialActions from '../actions/OfficialActions'
import { allGovernmentsLabel, governmentsHref, governmentsLine, governmentsList, PHONE_GOVERNMENTS, nextStepsPlan, noMeetingsLine, OPEN_FIND_TOWN_EVENT, type NextStepsLoad } from '../../utils/nextSteps'
import { noNonprofits, placeOf } from '../../utils/topicOrganizations'
import { upcomingDate, upcomingKindLabel, upcomingPlace } from '../../utils/topicUpcoming'
import './storyCharts.css'
import './UpcomingPanel.css'
import { track } from '../../lib/analytics'
import AddToPhone from '../actions/AddToPhone'
import AddToAssistant from '../actions/AddToAssistant'
import FreeMedicinePanel from './FreeMedicinePanel'
import { HEALTH_SLUG, RENTALS_SLUG } from './mapLayer'

interface Props {
  topic: string
  stateCode?: string | null
  city?: string | null
  /** The scope label in effect ("National", "Texas", "Tuscaloosa"). */
  scopeLabel: string
  /** The topic in words ("data centers"). */
  subject: string
  /** The story's own path, for the links to its Coming up and Nonprofits screens. */
  basePath: string
}

const FIRST_MEETINGS = 3
const FIRST_NONPROFITS = 3
const loadOf = (q: { isPending: boolean; isError: boolean }): NextStepsLoad => (q.isPending ? 'loading' : q.isError ? 'error' : 'ready')

/**
 * "What you can do" (#1692): the last step before the reader's answer, whatever the data. From real records only:
 * upcoming meetings and hearings when there are any; otherwise how many governments in the place have their meetings
 * recorded (the API gives a count, not a list, so the screen links to where they are found); the nonprofits tied to the
 * topic there; and "Find your town". Where nothing is recorded it says so and says many governments aren't in yet.
 */
export default function NextStepsPanel({ topic, stateCode, city, scopeLabel, subject, basePath }: Props) {
  const upcomingQ = useTopicUpcoming(topic, stateCode, city)
  const nonprofitsQ = useTopicOrganizations(topic, stateCode, city)
  const cityScope = stateCode ? city : null
  const [params] = useSearchParams()
  const town = cityScope || params.get('city')?.trim() || null
  const coverageQ = useQuery({
    queryKey: ['coverage', 'recorded-meetings', stateCode ?? '', cityScope ?? ''],
    queryFn: () => fetchRecordedCoverage(stateCode ?? undefined, cityScope),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  const plan = nextStepsPlan({
    upcoming: { load: loadOf(upcomingQ), data: upcomingQ.data },
    nonprofits: { load: loadOf(nonprofitsQ), data: nonprofitsQ.data },
    coverage: { load: loadOf(coverageQ), data: coverageQ.data },
  })
  const screenHref = (id: string) => {
    const p = new URLSearchParams()
    if (stateCode) p.set('state', stateCode)
    if (stateCode && cityScope) p.set('city', cityScope)
    p.set('screen', id)
    return `${basePath}?${p.toString()}`
  }
  // #2323: following a way in is engagement (select_content), with the topic and state; never who or what was clicked.
  // The conversions are the actions themselves: MeetingActions fires add_* / share_* / send_text per item (#2353).
  const acted = (kind: string) => () => track('select_content', { content_type: kind, topic, state_code: stateCode ?? undefined })
  const govLine = governmentsLine(plan.governments, coverageQ.data, scopeLabel)
  const govs = governmentsList(coverageQ.data)
  const meetings = upcomingQ.data?.items.slice(0, FIRST_MEETINGS) ?? []
  const orgs = nonprofitsQ.data?.items.slice(0, FIRST_NONPROFITS) ?? []

  return (
    <div className="sc-block np ns" data-testid="next-steps">
      <p className="sc-h">What you can do on {subject} · {scopeLabel}</p>

      <p className="la-sub">Meetings</p>
      {plan.meetings === 'loading' && <p className="sc-note" role="status">Loading what&apos;s coming up…</p>}
      {plan.meetings === 'error' && <p className="sc-note">What&apos;s coming up could not be loaded right now.</p>}
      {plan.meetings === 'list' && (
        <>
          <ul className="np-list">
            {meetings.map((i) => (
              <li key={i.upcoming_id} className="np-item">
                <p className="np-name">
                  <a href={i.source_url} target="_blank" rel="noopener noreferrer" onClick={acted('meeting_source')}>
                    {upcomingDate(i.date)} · {i.title ?? i.body_name ?? 'Meeting'}
                  </a>
                </p>
                <p className="up-meta">{[upcomingKindLabel(i), upcomingPlace(i)].filter(Boolean).join(' · ')}</p>
                <MeetingActions item={i} topic={topic} subject={subject} />
              </li>
            ))}
          </ul>
          <p className="sc-note">
            <Link to={`${screenHref('upcoming')}`}>All of what&apos;s coming up →</Link>
          </p>
        </>
      )}
      {plan.meetings === 'none' && <p className="sc-note">{noMeetingsLine(scopeLabel)}</p>}
      {plan.governments === 'loading' && plan.meetings !== 'loading' && <p className="sc-note" role="status">Loading the governments we record…</p>}
      {govLine && (
        <p className="sc-note">
          {govLine}
        </p>
      )}
      {plan.governments === 'count' && govs.length > 0 && (
        <ul className="np-list" data-testid="next-steps-governments">
          {govs.map((g, i) => (
            <li key={g.id} className="np-item" data-fit-extra={i >= PHONE_GOVERNMENTS ? '' : undefined}>
              <p className="np-name">
                <Link to={g.href} onClick={acted('government')}>{g.name}</Link>
              </p>
              <p className="up-meta">
                {g.meetings.toLocaleString('en-US')} {g.meetings === 1 ? 'meeting' : 'meetings'}
                {g.last ? ` · latest ${g.last}` : ''}
              </p>
            </li>
          ))}
        </ul>
      )}
      {plan.governments === 'count' && (
        <p className="sc-note">
          <Link to={governmentsHref(stateCode, cityScope)}>{allGovernmentsLabel(coverageQ.data)}</Link>
        </p>
      )}
      {plan.governments === 'unavailable' && <p className="sc-note">How many governments we record here could not be loaded right now.</p>}

      {/* #2360: who decides here, with an official phone or email; a town scope only (state legislators depend on an address). */}
      {stateCode && cityScope && (
        <>
          <p className="la-sub">Contact your officials</p>
          <OfficialActions topic={topic} stateCode={stateCode} city={cityScope} subject={subject} />
          {/* #4059: what only the city can answer about its rental rules. */}
          {topic === RENTALS_SLUG && <AskCity topic={topic} stateCode={stateCode} city={cityScope} />}
        </>
      )}

      {/* #4251: the reader's own town, also when the story itself shows the whole state; the line names the town. */}
      {stateCode && town && <NewsletterSignupByName stateCode={stateCode} city={town} />}

      <p className="la-sub">Nonprofits</p>
      {plan.nonprofits === 'loading' && <p className="sc-note" role="status">Loading nonprofits…</p>}
      {plan.nonprofits === 'error' && <p className="sc-note">The nonprofits could not be loaded right now.</p>}
      {plan.nonprofits === 'none' && <p className="sc-note">{noNonprofits(scopeLabel)}</p>}
      {plan.nonprofits === 'list' && (
        <ul className="np-list">
          {orgs.map((o) => (
            <li key={o.master_org_id} className="np-item">
              <p className="np-name">
                <Link to={`/organizations/${encodeURIComponent(o.master_org_id)}`} onClick={acted('nonprofit')}>{o.org_name}</Link>
              </p>
              <p className="up-meta">{placeOf(o)}</p>
            </li>
          ))}
        </ul>
      )}
      {plan.nonprofits === 'list' && (nonprofitsQ.data?.total ?? 0) > orgs.length && (
        <p className="sc-note">
          <Link to={`${screenHref('nonprofits')}`}>All {(nonprofitsQ.data?.total ?? 0).toLocaleString('en-US')} nonprofits →</Link>
        </p>
      )}

      {/* #2945: the Access to health care story adds the drug-company programs that give medicine free. */}
      {topic === HEALTH_SLUG && <FreeMedicinePanel stateCode={stateCode} />}

      <p className="la-sub">Your town</p>
      <button type="button" className="lm-chip" onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))}>
        📍 Find your town
      </button>
      {/* #2367: the site on the reader's home screen, where the browser allows it. */}
      <div style={{ marginTop: 8 }}>
        <AddToPhone />
      </div>
      {/* #2307: hidden until the hosted MCP address is set at build time. */}
      <AddToAssistant />
    </div>
  )
}
