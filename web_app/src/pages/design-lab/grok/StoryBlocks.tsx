import { Link } from 'react-router-dom'
import { highlightSnippet } from '../../../lib/highlight'
import { formatCount } from './format'
import type { LabStory } from './useCivicStories'
import { useUpcoming } from './useUpcoming'
import { useLabPlace } from './place'

export function StoryCard({ story, featured = false }: { story: LabStory; featured?: boolean }) {
  const Heading = featured ? 'h2' : 'h3'
  return (
    <article className={`rounded-2xl border border-stone-200 bg-white p-5 shadow-sm ${featured ? 'p-6 md:p-8' : ''}`}>
      <p className="font-mono text-xs uppercase tracking-wide text-stone-700">{story.label}</p>
      <Heading className={`font-display mt-2 ${featured ? 'text-4xl md:text-5xl' : 'text-2xl'}`}>
        {story.pending ? 'Loading the count…' : story.count == null ? 'No count for this place' : `${formatCount(story.count)} ${story.countNoun}`}
      </Heading>
      <p className="mt-2 text-sm font-semibold text-stone-800">
        Scope: {story.figureLabel}
      </p>
      {story.widenNote && <p className="mt-1 text-sm font-semibold text-primary-700">{story.widenNote}</p>}
      {story.error && <p className="mt-3 text-sm">This record could not be loaded.</p>}
      {!story.pending && !story.quote && !story.error && (
        <p className="mt-4 text-stone-700">No verbatim passage in this scope.</p>
      )}
      {story.quote && (
        <blockquote className="mt-4 border-l-4 border-primary-700 pl-4">
          <p className="lab-quote">“{highlightSnippet(story.quote)}”</p>
          <footer className="mt-3 flex flex-wrap gap-2 text-sm">
            {story.speaker && <span className="rounded-full bg-stone-100 px-3 py-1 font-semibold text-stone-900">{story.speaker}{story.role ? `, ${story.role}` : ''}</span>}
            {story.where && <span className="rounded-full bg-stone-100 px-3 py-1 text-stone-800">{story.where}</span>}
            {story.when && <span className="rounded-full bg-stone-100 px-3 py-1 text-stone-800">{story.when}</span>}
          </footer>
        </blockquote>
      )}
      {story.sourceUrl && (
        <p className="mt-4">
          <a
            className="inline-flex min-h-11 items-center rounded-full bg-teal-50 px-4 font-semibold text-primary-700 underline"
            href={story.sourceUrl}
            {...(story.sourceUrl.startsWith('http') ? { target: '_blank', rel: 'noreferrer' } : {})}
          >
            {story.sourceLabel}
          </a>
        </p>
      )}
    </article>
  )
}

export function MeetingsBlock({ stateName, rail = false }: { stateName: string | null; rail?: boolean }) {
  const place = useLabPlace()
  const upcoming = useUpcoming(place.stateCode, place.city, stateName)
  return (
    <section id="meetings" aria-labelledby="meetings-title" className={rail ? '' : 'mx-auto mt-14 max-w-6xl px-4'}>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="meetings-title" className="font-display text-3xl">
          Upcoming meetings
        </h2>
        <p className="text-sm font-semibold text-stone-800">Scope: {upcoming.scopeLabel ?? place.label}</p>
      </div>
      {upcoming.widenNote && <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm font-semibold text-stone-900">{upcoming.widenNote}</p>}
      {upcoming.pending && <p className="mt-4">Loading meetings…</p>}
      {upcoming.error && <p className="mt-4">Upcoming meetings could not be loaded.</p>}
      {!upcoming.pending && upcoming.meetings.length === 0 && (
        <p className="mt-4 text-stone-700">No upcoming meetings on data centers or Flock cameras for {place.label}.</p>
      )}
      {upcoming.meetings.length > 0 && (
      <ol className="mt-4 divide-y divide-stone-200 rounded-2xl border border-stone-200 bg-white">
        {(upcoming.scopeLabel ? upcoming.meetings.slice(0, 3) : upcoming.meetings.slice(0, 6)).map((meeting) => (
          <li key={meeting.id} className="px-4 py-4">
            <p className="font-mono text-xs uppercase tracking-wide text-stone-700">{meeting.dateLabel} · {meeting.topicLabel}</p>
            <p className="mt-1 font-semibold">{meeting.title}</p>
            {meeting.where && <p className="text-sm text-stone-700">{meeting.where}</p>}
            <a className="mt-2 inline-block text-sm font-semibold text-primary-700 underline" href={meeting.sourceUrl} target="_blank" rel="noreferrer">
              {meeting.sourceLabel}
            </a>
          </li>
        ))}
      </ol>
      )}
    </section>
  )
}

export function NumbersLink() {
  const place = useLabPlace()
  const params = new URLSearchParams({ view: 'numbers' })
  if (place.stateCode) params.set('state', place.stateCode)
  if (place.city) params.set('city', place.city)
  if (place.countyGeoid) params.set('county', place.countyGeoid)
  return (
    <Link className="font-semibold text-primary-700 underline" to={`/design-lab/grok/map?${params.toString()}`}>
      Open the place explorer
    </Link>
  )
}
