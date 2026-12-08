import type { AnalyticsEvent, AnalyticsParams, ShareMethod } from '../lib/analytics'

export type TrackCall = [AnalyticsEvent, AnalyticsParams]

/** The events "Contact your official" fires (#2360), as data so they can be tested. */
export function officialActionEvents(topic: string, stateCode: string) {
  const base: AnalyticsParams = { topic, state_code: stateCode, level: 'local' }
  return {
    open: [['select_content', { topic, state_code: stateCode, content_type: 'action_open', item_id: 'representative' }]] as TrackCall[],
    call: [['call_representative', base]] as TrackCall[],
    email: [['email_representative', base]] as TrackCall[],
    share: (method: ShareMethod): TrackCall[] => [
      ['share_representative', { ...base, method, for_someone_else: true }],
      ...(method === 'text' ? ([['send_text', { topic, state_code: stateCode, content_type: 'representative' }]] as TrackCall[]) : []),
    ],
  }
}
