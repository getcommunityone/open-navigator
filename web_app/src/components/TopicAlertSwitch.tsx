/**
 * A followed topic's alerts switch (#3578): "Alerts for [topic]", on or off. They always show on the website;
 * whether email carries them too is the reader's choice in Settings (#4295).
 *
 * Shown on the story page once the reader follows the topic, and in Settings → Following for every followed topic. The
 * setting is the server's (`notify` on the follow); while it is unknown nothing is shown, never a guessed state. A topic
 * followed before alerts existed shows the switch off: the reader turns it on. GA `subscribe` / `unsubscribe` with
 * `content_type=topic_alert` fire only after the server says it changed.
 *
 * An alert is a confirmed agenda item on the topic in a place the reader follows (design Decision 6), so a reader who
 * follows no place is told so: "Follow a place to get alerts for this topic".
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md.
 */
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchMyFollows, followKeys, useFollowNotify, type FollowItem } from '../lib/follows'
import EmailSwitch from './EmailSwitch'

export interface TopicAlertSwitchProps {
  targetId: string
  /** The topic's name: "Alerts for Data centers". */
  name?: string | null
  /** The setting, when the page already has it (Settings → Following); otherwise read from the reader's follow. */
  on?: boolean
  /** Say "Follow a place to get alerts for this topic" when the reader follows no place (off where a list says it once). */
  placeHint?: boolean
}

// eslint-disable-next-line react-refresh/only-export-components
export function topicAlertLabel(name?: string | null): string {
  return `Alerts for ${name || 'this topic'}`
}

// eslint-disable-next-line react-refresh/only-export-components
export const FOLLOW_A_PLACE = 'Follow a place to get alerts for this topic'

/** "Follow a place to get alerts for this topic", only once the server says the reader follows no place. */
export function FollowAPlaceHint({ enabled = true }: { enabled?: boolean }) {
  const places = useQuery<FollowItem[]>({
    queryKey: followKeys.list('place'),
    queryFn: () => fetchMyFollows('place'),
    enabled,
    retry: false,
    staleTime: 30_000,
  })
  if (!enabled || !places.data || places.data.length > 0) return null
  return (
    <p className="text-sm text-gray-600" data-testid="follow-a-place">
      <Link to="/jurisdictions" className="font-medium text-teal-800 hover:underline">
        {FOLLOW_A_PLACE}
      </Link>
    </p>
  )
}

export default function TopicAlertSwitch({ targetId, name, on: known, placeHint = true }: TopicAlertSwitchProps) {
  const n = useFollowNotify('topic', targetId, { enabled: true, known })
  if (n.on === null) return null
  return (
    <div className="inline-flex flex-col items-start gap-1">
      <EmailSwitch
        label={topicAlertLabel(name)}
        on={n.on}
        busy={n.busy}
        error={n.error}
        onChange={n.set}
        testId="topic-alert-switch"
      />
      {n.on && <FollowAPlaceHint enabled={placeHint} />}
    </div>
  )
}
