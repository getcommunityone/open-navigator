import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchTopicPlaceMeetings } from '../../api/topics'
import { highlightSnippet, excerptAroundMark } from '../../lib/highlight'
import { meetingDateLabel, visibleMeetings } from './countyPlaces'

interface Props {
  /** `data-centers` or a topic id: the story's topic in the meetings endpoint's words. */
  topic: string | number
  stateCode: string
  countyName: string
  /** jurisdiction_ids of the governments in the county that have meetings on record (the map's rows). */
  placeIds: string[]
  /** What the story is about ("data centers"), for the empty line. */
  subject?: string
}

/**
 * "Meetings in <County>" (#1894): the county's meetings on the topic, newest first, each linked, with the verbatim passage
 * that matched. Mounted only once a county is clicked, so nothing is fetched until then. Loading, error and empty are
 * each said in words; nothing is filled in.
 */
export default function CountyMeetings({ topic, stateCode, countyName, placeIds, subject = 'this topic' }: Props) {
  const [all, setAll] = useState(false)
  const q = useQuery({
    queryKey: ['county-meetings', topic, stateCode, placeIds.join(',')],
    queryFn: () => fetchTopicPlaceMeetings(topic, stateCode, placeIds),
    staleTime: 5 * 60_000,
    retry: 1,
    enabled: placeIds.length > 0,
  })
  const heading = <h4 className="stance-county-meetings-h">Meetings in {countyName}</h4>
  let body
  if (q.isPending) body = <p className="stance-note" role="status">Loading meetings in {countyName}…</p>
  else if (q.isError || !q.data?.available) body = <p className="stance-note" role="status">Meetings in {countyName} could not be loaded.</p>
  else if (q.data.items.length === 0) body = <p className="stance-note" role="status">No meetings on {subject} on record in {countyName}.</p>
  else {
    const { shown, hidden } = visibleMeetings(q.data.items, all)
    body = (
      <>
        <ul className="stance-county-meetings-list">
          {shown.map((m) => {
            const label = [meetingDateLabel(m.meeting_date), m.jurisdiction_name, m.meeting_title].filter(Boolean).join(' · ')
            const internal = m.url?.startsWith('/')
            return (
              <li key={m.meeting_id} data-testid="county-meeting">
                {m.url ? (
                  internal ? <Link to={m.url} className="folio-link-btn">{label}</Link>
                    : <a href={m.url} className="folio-link-btn" target="_blank" rel="noopener noreferrer">{label}</a>
                ) : label}
                {m.snippet && <blockquote className="stance-note">{highlightSnippet(excerptAroundMark(m.snippet))}</blockquote>}
              </li>
            )
          })}
        </ul>
        {(hidden > 0 || all) && q.data.items.length > 3 && (
          <button type="button" className="folio-link-btn" aria-expanded={all} onClick={() => setAll((v) => !v)}>
            {all ? 'Fewer' : `More (${hidden})`}
          </button>
        )}
        {q.data.total > q.data.items.length && (
          <p className="stance-note">Showing the newest {q.data.items.length} of {q.data.total.toLocaleString('en-US')} meetings.</p>
        )}
      </>
    )
  }
  return <section className="stance-county-meetings" data-testid="county-meetings">{heading}{body}</section>
}
