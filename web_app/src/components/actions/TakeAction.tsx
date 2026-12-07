import { useTopicUpcoming } from '../../hooks/useTopicUpcoming'
import { meetingConversion, track, type MeetingKind, type ShareMethod } from '../../lib/analytics'
import { actionMeeting, googleCalendarUrl, icsFile, meetingText, meetingVoiceScript, type ActionMeeting } from '../../utils/actionScripts'
import { upcomingDate } from '../../utils/topicUpcoming'
import AddToPhone from './AddToPhone'
import ForSomeoneElse from './ForSomeoneElse'
import './actions.css'

interface Props {
  topic: string
  stateCode?: string | null
  city?: string | null
  /** The topic in words ("data centers"). */
  subject: string
}

const KINDS: readonly MeetingKind[] = ['meeting', 'hearing', 'deadline', 'bill_action', 'event', 'conference']

function downloadIcs(m: ActionMeeting) {
  const url = URL.createObjectURL(new Blob([icsFile(m)], { type: 'text/calendar;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = 'meeting.ics'
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/**
 * "Take action" (#2305): the one thing to do next, at the top of "What you can do". The next meeting or hearing on the
 * topic in the place, from `topic_upcoming`: add it to a calendar, or send it to someone you're helping as a text, a
 * voice-message script or copied words. Then "Add to your phone". Where nothing is on the calendar, it says so. Each
 * action reports its own conversion (#2323, #2325), with the topic and state only.
 */
export default function TakeAction({ topic, stateCode, city, subject }: Props) {
  const q = useTopicUpcoming(topic, stateCode, city)
  const item = q.data?.items.find((i) => actionMeeting(i))
  const m = item ? actionMeeting(item) : null
  const kind = item && KINDS.includes(item.kind as MeetingKind) ? (item.kind as MeetingKind) : 'meeting'
  const conv = meetingConversion(kind)
  const base = { topic, state_code: stateCode ?? undefined }
  const added = (method: string) => track(conv.add, { ...base, method })
  const sent = (method: ShareMethod) => {
    track(conv.share, { ...base, method, for_someone_else: true })
    if (method === 'text') track('send_text', { ...base, content_type: 'meeting' })
  }

  return (
    <div className="ta" data-testid="take-action">
      <p className="sc-h">Take action</p>
      {q.isPending && <p className="sc-note" role="status">Finding the next meeting…</p>}
      {q.isError && <p className="sc-note">The next meeting could not be loaded right now.</p>}
      {q.isSuccess && !m && <p className="sc-note">No upcoming meeting on {subject} is on record here yet.</p>}
      {m && (
        <div data-take-action-meeting={m.id}>
          <p className="ta-what">
            Go to the next one: {upcomingDate(m.date)}
            {m.time ? `, ${m.time}` : ''} · {m.title}
          </p>
          <p className="ta-meta">{[m.kindLabel, m.body, m.place, m.location].filter(Boolean).join(' · ')}</p>
          <div className="ta-row">
            <button type="button" className="lm-chip" data-action="ics" onClick={() => { downloadIcs(m); added('ics') }}>
              📅 Add to calendar
            </button>
            <a className="lm-chip" href={googleCalendarUrl(m)} target="_blank" rel="noopener noreferrer" data-action="gcal" onClick={() => added('google_calendar')}>
              Google Calendar
            </a>
            {m.url && (
              <a className="lm-chip" href={m.url} target="_blank" rel="noopener noreferrer" onClick={() => track('select_content', { ...base, content_type: 'meeting_source' })}>
                Agenda and details
              </a>
            )}
          </div>
          <ForSomeoneElse text={meetingText(m, subject)} voiceScript={meetingVoiceScript(m, subject)} onSent={sent} />
        </div>
      )}
      <div className="ta-row">
        <AddToPhone />
      </div>
    </div>
  )
}
