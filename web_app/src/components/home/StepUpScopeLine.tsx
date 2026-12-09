import type { ResolvedScope } from '../../utils/resolveStoryScope'

interface Props {
  resolved: ResolvedScope
  /** #2712 (owner): the meeting counts sit on the map's KPI strip, so the line says only why it stepped up. */
  countOnStrip?: boolean
}

/**
 * The scope label for a story that stepped up a level (#1285, #2469): one line above the headline at every width,
 * "📍 Tuscaloosa · 2 meetings, too few — showing Alabama". The count is the asked place's real count; when it is unknown
 * the line says "too few meetings". Renders nothing when the story speaks for the place asked. The headline names
 * `resolved`'s level, so the line and the headline never name different places.
 */
export default function StepUpScopeLine({ resolved, countOnStrip = false }: Props) {
  if (!resolved.reason || !resolved.askedName) return null
  const shown = resolved.level === 'national' ? 'the whole country' : (resolved.stateName ?? 'the state')
  const n = resolved.askedMeetings
  const count = n == null || countOnStrip ? 'too few meetings' : `${n.toLocaleString('en-US')} ${n === 1 ? 'meeting' : 'meetings'}, too few`
  return (
    <p className="home-story-stepup" data-testid="step-up-scope" data-shown-level={resolved.level}>
      <span>
        <span aria-hidden="true">📍 </span>
        {resolved.askedName} · {count} — showing {shown}
      </span>
    </p>
  )
}
