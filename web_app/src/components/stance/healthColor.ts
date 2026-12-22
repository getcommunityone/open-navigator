import { SITE_INK } from './siteMarkers'

/**
 * The health center layer's one colour (#2960): the locations ink (#3101, owner 2026-12-11), dark grey like the camera
 * and data center marks. Never teal, which means "for" on our maps.
 */
export const HEALTH_COLOR = SITE_INK

/**
 * Hospitals on the Care locations layer (#3128): square and dark magenta, so they read apart from the round grey health
 * centers. No other layer or side uses it (teal is "for", red "against", blue job centers, purple stations, amber parks).
 * 6.3:1 on white, so a white count on a group reads (WCAG AA).
 */
export const HOSPITAL_COLOR = '#A21CAF'
