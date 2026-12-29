// The top of a decision's page and of a meeting's page (#5569, from the prototypes of December 2026): the meeting's picture
// with what it is about, where and when, and how it came out; then Watch, Save, Share and Follow. One component draws both,
// so the two pages always open the same way. A missing value is left out or said to be missing, never filled in.
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Landmark } from 'lucide-react'
import type { SavedEntry } from '../../lib/savedDecisions'
import { townPath } from '../../utils/townPaths'
import FollowTargetButton from '../FollowTargetButton'
import SaveDecisionButton from '../SaveDecisionButton'
import ShareRecord from './ShareRecord'
import { useRecordPicture } from './useRecordPicture'

export interface RecordTopProps {
  title: string
  topic?: string | null
  /** The town as it is read ("Tuscaloosa, Alabama"). With no id we can stand behind, it is plain words and has no Follow. */
  town: { label: string; id?: string | null; name?: string | null; stateCode?: string | null }
  /** The body and date of a decision, which open the meeting's page. A meeting's own page has them in its title. */
  meeting?: { label: string; to: string | null } | null
  /** "Regular meeting", "Work session"…, when the record says. */
  kind?: string | null
  videoId?: string | null
  /** The result and its vote, or a meeting's decisions by result. */
  result?: ReactNode
  /** The button that plays the recording; none when there is no recording. */
  watch?: ReactNode
  save: SavedEntry
  /** Our own page's path, which Share gives out. */
  path: string
  /** What was decided, the words spoken and the source. */
  children?: ReactNode
}

/** The white button on the picture, the one the cards use. */
// eslint-disable-next-line react-refresh/only-export-components
export const WATCH_CLASS =
  'inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-white px-4 text-base font-bold text-[#115e59] no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white'
const ON_PICTURE =
  'inline-flex min-h-[44px] items-center text-white underline underline-offset-4 hover:decoration-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white sm:min-h-0'

/** A long headline is set smaller, and every one on a phone, so the start of the decision is on the first screen (#5365). */
function titleSize(title: string): string {
  if (title.length > 110) return 'text-xl sm:text-[1.625rem]'
  return title.length > 60 ? 'text-[1.375rem] sm:text-[2rem]' : 'text-2xl sm:text-[2.25rem]'
}

/** "City Council" beside "Bellevue City Council, May 20, 2025" says the same thing twice. */
const saysKind = (meeting: string, kind: string) => meeting.toLowerCase().includes(kind.trim().toLowerCase())

export default function RecordTop({ title, topic, town, meeting, kind, videoId, result, watch, save, path, children }: RecordTopProps) {
  const { image, credit } = useRecordPicture(videoId, town.id)
  return (
    <section aria-labelledby="record-title" className="mb-6 overflow-hidden rounded-2xl border border-stone-200 bg-white" data-testid="record-top">
      {/* `clip`, not only `hidden`: a hidden box still scrolls when a button in it takes the focus, and the words move off it. */}
      <div className="relative overflow-hidden overflow-clip bg-[#134e4a] text-white" data-testid="record-face">
        {image}
        {/* The words keep their own dark ground, so they can be read over any picture. The right side of a wide picture shows. */}
        {image && <div aria-hidden="true" className="absolute inset-0 bg-black/70 sm:bg-transparent sm:bg-[linear-gradient(to_right,rgba(0,0,0,0.86),rgba(0,0,0,0.72)_68%,rgba(0,0,0,0.3))]" />}
        <div className={`relative flex flex-col px-4 pb-2 pt-3 sm:px-6 sm:pb-5 sm:pt-6 ${image ? 'sm:min-h-[300px]' : ''}`}>
          <div className="sm:max-w-[66%]">
            <p className="m-0 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm font-semibold">
              <span className="inline-flex items-center gap-1.5 rounded bg-[#0f766e] px-2 py-0.5">
                <Landmark size={14} aria-hidden="true" />
                Public meeting
              </span>
              {topic && <span data-testid="record-topic">{topic}</span>}
            </p>
            <h1 id="record-title" className={`m-0 mt-2 font-display sm:mt-3 font-bold leading-tight text-white [text-wrap:balance] ${titleSize(title)}`}>
              {title}
            </h1>
            <p className="m-0 mt-1 flex flex-wrap items-center gap-x-4 text-base font-semibold sm:mt-3 sm:gap-y-1">
              {town.label &&
                (town.id ? (
                  <Link to={townPath(town.id)} className={ON_PICTURE} data-testid="record-town">{town.label}</Link>
                ) : (
                  <span data-testid="record-town">{town.label}</span>
                ))}
              {meeting &&
                (meeting.to ? (
                  <Link to={meeting.to} className={ON_PICTURE} data-testid="record-meeting">{meeting.label}</Link>
                ) : (
                  <span data-testid="record-meeting">{meeting.label}</span>
                ))}
              {kind && !saysKind(meeting?.label ?? title, kind) && <span className="font-normal" data-testid="meeting-type">{kind}</span>}
            </p>
          </div>
          <div className="mt-auto flex flex-wrap items-center justify-between gap-x-4 gap-y-3 pt-2 sm:pt-4">
            {result && <div className="min-w-0 sm:max-w-[66%]">{result}</div>}
            <div className="empty:hidden sm:ml-auto">{watch}</div>
          </div>
          {credit && (
            <div className="mt-2 flex justify-end sm:mt-3 text-right text-xs text-white">
              <div className="rounded bg-black/70 px-1.5 py-0.5 [&_p]:m-0 [&_p]:max-w-none [&_p]:text-white" data-testid="record-credit">{credit}</div>
            </div>
          )}
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 px-4 pt-3 sm:gap-y-2 sm:px-6 sm:pt-4" data-testid="record-row">
        <span className="contents" data-testid="record-save"><SaveDecisionButton entry={save} /></span>
        <ShareRecord path={path} title={title} />
        {town.id && town.name && (
          // Following a town turns on its weekly email: the line beside the button says so before the press (#5479).
          // The three buttons share a row where they fit; the line and a signed-out reader's sign-in prompt go under it.
          <span className="contents [&_[data-testid=follow-target]>div>button]:rounded-full [&_[role=dialog]]:w-full" data-testid="record-follow">
            <FollowTargetButton
              targetType="place"
              targetId={town.id}
              name={town.name}
              stateCode={town.stateCode}
              label={`Follow ${town.name}`}
              showCount={false}
              quiet
              inRow
            />
          </span>
        )}
      </div>
      <div className="px-4 pb-5 pt-2 sm:px-6 sm:pt-4">{children}</div>
    </section>
  )
}
