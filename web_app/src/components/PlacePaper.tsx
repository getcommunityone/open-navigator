import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEdition, fetchEditionList } from '../api/editions'
import type { EditionDetail, EditionLine } from '../api/editions'
import { NEWSLETTER_NAME, newsletterTitle } from '../utils/newsletter'
import { dayLabel, weekLabel } from '../pages/ThisWeek'
import { storyLink } from '../utils/townFront'

/**
 * The place paper (#3555), shown to readers as "Our Town Weekly" (#4213): the launch version of the weekly edition, a small local-newspaper box at the top of a
 * place page (design: web_docs/docs/development/weekly-edition-design.md, "Pages").
 *
 *   masthead   "[Place] · week of [dates]", the latest week with recorded meetings
 *   headline   the top decision's title, word for word; else "N meetings recorded"
 *   lines      up to 3 each of Decisions made, Meetings held and Coming up (agenda titles), each linked to its record
 *   link       "Read the full edition" -> /this-week/<jurisdiction_id>/<week_start>
 *
 * A place with no week of meetings says "No meetings recorded for [Place] yet." and nothing else: no numbers, no
 * stand-in lines (CLAUDE.md, No Fabricated Data). Plain counts only, never trend words (CLAUDE.md, Trends Are Shares).
 * "Coming up" reads the newest edition (its next week is this week) and keeps only items not yet past.
 */

const MAX_LINES = 3

function localIsoDate(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${m}-${day}`
}

function byRank(lines: EditionLine[] | undefined): EditionLine[] {
  return [...(lines ?? [])].sort((a, b) => a.rank_in_section - b.rank_in_section)
}

/** The headline: the top decision's title as the record has it, else the plain meeting count. */
export function paperHeadline(edition: EditionDetail): string {
  const top = byRank(edition.sections.decisions).find((l) => l.title && l.title.trim())
  if (top?.title) return top.title
  const n = edition.meeting_count
  return `${n.toLocaleString()} ${n === 1 ? 'meeting' : 'meetings'} recorded`
}

/** Agenda items from the newest edition's "next week" that haven't passed by `today` (yyyy-mm-dd). */
export function comingUpLines(latest: EditionDetail | null | undefined, today: string): EditionLine[] {
  return byRank(latest?.sections.next_week).filter((l) => l.title && l.occurred_on != null && l.occurred_on >= today)
}

function PaperLine({ line, rollup }: { line: EditionLine; rollup: boolean }) {
  const from = rollup && line.from_name ? line.from_name.split(',')[0] : null
  // Our own page, never the source site (#4893).
  const to = storyLink(line)
  return (
    <li className="py-1 text-sm">
      {from && <span className="text-gray-500">{from}: </span>}
      {to ? (
        <Link to={to} className="text-gray-900 hover:underline">
          {line.title}
        </Link>
      ) : (
        <span className="text-gray-900">{line.title}</span>
      )}
      {line.occurred_on && <span className="text-gray-500"> · {dayLabel(line.occurred_on)}</span>}
    </li>
  )
}

function PaperSection({ title, lines, rollup, testId }: { title: string; lines: EditionLine[]; rollup: boolean; testId: string }) {
  const shown = lines.filter((l) => l.title && l.title.trim()).slice(0, MAX_LINES)
  if (shown.length === 0) return null
  return (
    <section className="mt-3" data-testid={testId}>
      <h4 className="text-sm font-bold text-gray-700">{title}</h4>
      <ul>
        {shown.map((l) => (
          <PaperLine key={l.weekly_edition_item_id} line={l} rollup={rollup} />
        ))}
      </ul>
    </section>
  )
}

function Box({ children, testId }: { children: React.ReactNode; testId: string }) {
  return (
    <section
      className="mb-6 rounded-lg border-2 border-gray-800 bg-white p-5 font-serif"
      data-testid={testId}
      aria-label={NEWSLETTER_NAME}
    >
      {children}
    </section>
  )
}

/** The box for one edition (the latest week with meetings), with "Coming up" from the newest edition. */
export function PlacePaperView({
  edition,
  comingUp,
}: {
  edition: EditionDetail
  comingUp: EditionLine[]
}) {
  const rollup = edition.edition_kind === 'county_rollup'
  return (
    <Box testId="place-paper">
      <p className="border-b border-gray-300 pb-2 text-sm font-semibold text-gray-700" data-testid="place-paper-masthead">
        {newsletterTitle(edition.display_name)}
        <span className="block font-normal text-gray-600">Week of {weekLabel(edition.week_start)}</span>
      </p>
      <h3 className="mt-3 text-2xl font-bold leading-snug text-gray-900" data-testid="place-paper-headline">
        {paperHeadline(edition)}
      </h3>
      <PaperSection title="Decisions made" lines={byRank(edition.sections.decisions)} rollup={rollup} testId="place-paper-decisions" />
      <PaperSection title="Meetings held" lines={byRank(edition.sections.meetings)} rollup={rollup} testId="place-paper-meetings" />
      <PaperSection title="Coming up" lines={comingUp} rollup={rollup} testId="place-paper-coming-up" />
      <Link
        to={`/this-week/${encodeURIComponent(edition.jurisdiction_id)}/${edition.week_start}`}
        className="mt-4 inline-block font-sans text-sm font-semibold text-[#1d6b5f] hover:underline"
        data-testid="place-paper-full-edition"
      >
        Read the full edition
      </Link>
    </Box>
  )
}

export function PlacePaperEmpty({ placeName }: { placeName: string | null | undefined }) {
  return (
    <Box testId="place-paper-empty">
      <p className="text-gray-700">
        {placeName ? `No meetings recorded for ${placeName} yet.` : 'No meetings recorded here yet.'}
      </p>
    </Box>
  )
}

/**
 * The place paper for a place page. `jurisdictionId` may be the census geoid the Places list links with; the API
 * answers the canonical id (#3555). `fallbackName` is the page's own name for the place, used only when the editions
 * API has none.
 */
export default function PlacePaper({
  jurisdictionId,
  fallbackName,
  today = localIsoDate(new Date()),
}: {
  jurisdictionId: string
  fallbackName?: string | null
  today?: string
}) {
  const list = useQuery({
    queryKey: ['editions', 'list', jurisdictionId],
    queryFn: () => fetchEditionList({ jurisdictionId }),
  })
  const canonicalId = list.data?.jurisdiction_id ?? jurisdictionId
  const editions = list.data?.editions ?? []
  const meetingWeek = editions.find((e) => !e.is_quiet)?.week_start
  const newestWeek = editions[0]?.week_start
  const edition = useQuery({
    queryKey: ['editions', 'edition', canonicalId, meetingWeek],
    queryFn: () => fetchEdition(canonicalId, meetingWeek!),
    enabled: Boolean(meetingWeek),
  })
  const newest = useQuery({
    queryKey: ['editions', 'edition', canonicalId, newestWeek],
    queryFn: () => fetchEdition(canonicalId, newestWeek!),
    enabled: Boolean(meetingWeek && newestWeek && newestWeek !== meetingWeek),
  })

  const placeName = list.data?.display_name ?? fallbackName ?? null
  if (list.isLoading || (meetingWeek && edition.isLoading)) {
    return (
      <Box testId="place-paper-loading">
        <p className="text-sm text-gray-500">Loading {NEWSLETTER_NAME}…</p>
      </Box>
    )
  }
  if (list.isError || edition.isError) {
    return (
      <Box testId="place-paper-error">
        <p className="text-sm text-gray-600">We couldn’t load {NEWSLETTER_NAME}. Please try again.</p>
      </Box>
    )
  }
  if (!meetingWeek || !edition.data) return <PlacePaperEmpty placeName={placeName} />
  const latest = newestWeek === meetingWeek ? edition.data : newest.data
  return <PlacePaperView edition={edition.data} comingUp={comingUpLines(latest, today)} />
}
