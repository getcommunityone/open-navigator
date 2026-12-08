import type { UpcomingItem } from '../api/topicUpcoming'
import { meetingConversion, type AnalyticsEvent, type AnalyticsParams, type MeetingKind, type ShareMethod } from '../lib/analytics'

export type TrackCall = [AnalyticsEvent, AnalyticsParams]

/**
 * The events each control fires (#2353), as data so they can be tested. A nonprofit event counts as a shelter meeting only
 * from the served shelter list (#2285); that link lands with the shelter action, so every event is a nonprofit event here.
 */
export function meetingActionEvents(item: Pick<UpcomingItem, 'kind' | 'state_code'>, topic: string) {
  const conv = meetingConversion(item.kind as MeetingKind, false)
  const contentType = conv.share.replace(/^share_/, '')
  const base: AnalyticsParams = { topic, state_code: item.state_code }
  return {
    open: [['select_content', { ...base, content_type: 'action_open', item_id: 'meeting' }]] as TrackCall[],
    add: [[conv.add, base]] as TrackCall[],
    share: (method: ShareMethod): TrackCall[] => [
      [conv.share, { ...base, method, for_someone_else: true }],
      ...(method === 'text' ? ([['send_text', { ...base, content_type: contentType }]] as TrackCall[]) : []),
    ],
  }
}
