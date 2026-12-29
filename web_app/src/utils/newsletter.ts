/**
 * The weekly town newsletter's name (#4213), in one place: "Our Town Weekly", with the town's name at the end. Owner,
 * 2026-12-16. The email and the unsubscribe answer hold the same words in `core_lib/notify/newsletter.py`.
 */
export const NEWSLETTER_NAME = 'Our Town Weekly'

/** Shared first-screen button label across Home, National and town pages (#5342). */
export const FOLLOW_UPDATES_LABEL = 'Get weekly updates'

/** As a title: "Our Town Weekly · Tuscaloosa, Alabama"; the name alone while the place isn't known. */
export function newsletterTitle(place?: string | null): string {
  return place ? `${NEWSLETTER_NAME} · ${place}` : NEWSLETTER_NAME
}

/** Inside a sentence: "Our Town Weekly for Tuscaloosa, Alabama". */
export function newsletterFor(place?: string | null): string {
  return `${NEWSLETTER_NAME} for ${place || 'this place'}`
}
