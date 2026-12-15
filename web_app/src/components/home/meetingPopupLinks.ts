import { meetingPageHref, type MeetingRef } from '../../lib/meetingHref'

/**
 * #3399: where the meeting popup's three buttons go. All three open one of our own meeting pages: Summary and Transcript at
 * the page's `#summary` and `#transcript` sections, Watch video at the quote's moment (`?t=`). A button with no page to
 * open is null (the popup shows it disabled, with the reason); nothing is guessed.
 */
export interface MeetingLinks {
  summary: string | null
  transcript: string | null
  watch: string | null
}

export function meetingPopupLinks(ref: MeetingRef): MeetingLinks {
  const withTime = meetingPageHref(ref)
  if (!withTime) return { summary: null, transcript: null, watch: null }
  const base = withTime.split('#', 1)[0]!.split('?', 1)[0]!
  return {
    summary: `${base}#summary`,
    transcript: `${base}#transcript`,
    watch: withTime.split('#', 1)[0]!,
  }
}
