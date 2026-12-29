// What a town's front page leads with (#5542, from the prototype of 2026-12-28): its newest decisions, each on the card Home's
// feed uses, with what was decided in a sentence under the picture.
import type { MeetingCard } from '../../api/meetings'
import { justDecidedTitle } from '../../utils/townFront'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import FeedPostCard from '../feed/FeedPostCard'
import { townPost } from '../feed/posts'

export default function JustDecided({ meetings, decided, today, of }: {
  /** The meetings to show, newest first (`justDecided`), or the town's newest meetings when none of them holds a decision. */
  meetings: readonly MeetingCard[]
  /** False when these are simply the newest meetings, which the heading then says. */
  decided: boolean
  /** The reader's own date. */
  today: string
  /** Names the town in the heading, on a page that isn't the town's own ("Just decided in Testville, Alabama"). */
  of?: string
}) {
  if (meetings.length === 0) return null
  const title = decided ? justDecidedTitle(meetings[0]!.date, today) : 'Latest meetings'
  return (
    <section aria-labelledby="just-decided" data-testid="just-decided">
      <h2 id="just-decided" className="m-0 font-display text-2xl font-bold text-gray-900">
        {of ? `${title} in ${of}` : title}
      </h2>
      <ul className="m-0 mt-3 flex list-none flex-col gap-4 p-0">
        {meetings.map((m) => {
          const post = townPost(m)
          return (
            <li key={post.key}>
              <FeedPostCard post={post} />
            </li>
          )
        })}
      </ul>
      <p className="mt-3 text-sm text-gray-600" data-testid="just-decided-note">
        {decided && 'AI wrote these sentences from the meeting’s own record and can make mistakes. Details has the source. '}
        {NEUTRAL_LINE}
      </p>
    </section>
  )
}
