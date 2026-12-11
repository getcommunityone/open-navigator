import { SITE_INK } from './siteMarkers'

/**
 * The camera layer's one colour (#2229): the locations layers' shared navy (#2976, #3101), the same ink as the data center map's
 * bubbles (`CLUSTER_FILL`), so the locations layers read as one palette. Never teal or red, which mean for and against
 * on our maps (map colour rule).
 */
export const CAMERA_COLOR = SITE_INK
