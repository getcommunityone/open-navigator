// What was said when the meeting took the decision up (#5569): the machine transcript's own words, with the time. Shown
// only where decision_clip holds the decision (it never holds a school meeting or a moment about a child) and the words
// there are about it; otherwise nothing, never a stand-in.
import { formatTimestamp } from '../../lib/timestamp'
import { readableCase } from '../../lib/readableCase'
import { useMeetingVideo } from '../MeetingVideoContext'
import { mayQuote, spokenAt } from './momentWords'

export default function MomentWords({ hasClip, about }: { hasClip: boolean; about: string }) {
  const video = useMeetingVideo()
  const moment = hasClip ? video?.item : null
  if (!video || !moment) return null
  const words = spokenAt(video.cues, moment.seconds)
  if (!words || !mayQuote(words, about)) return null
  return (
    <figure className="m-0 mt-4 border-l-4 border-stone-300 pl-4" data-testid="record-words">
      <figcaption className="text-sm font-semibold text-stone-700">What was said at {formatTimestamp(moment.seconds)}</figcaption>
      <blockquote className="m-0 mt-1 text-base italic leading-relaxed text-stone-800">“{readableCase(words).replace(/[\s.,;:]+$/, '')}…”</blockquote>
      <p className="m-0 mt-1 text-sm text-stone-600">Machine transcript. It can mishear names, so check it against the recording.</p>
    </figure>
  )
}
