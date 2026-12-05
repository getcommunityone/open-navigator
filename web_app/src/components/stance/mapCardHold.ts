/**
 * How long a county's hover card is held while the pointer crosses other counties on its way to the card (#1715). The card
 * sits in the story's text column (#1768), so a mouse reaching its button or recording crosses the map's other counties first;
 * each county with no passage would drop the card the moment the pointer touched it.
 */
export const CARD_HOLD_MS = 800

/**
 * The wait before the map's hover moves to `next`. 0: move now (no card in a slot, or the next county has its own card, which
 * simply replaces this one). Otherwise a county with no card to show waits, and the pointer reaching the card cancels it, so the
 * map's outline and the card stay on the same county (label and data move together) until the mouse has had time to arrive.
 */
export function cardHoldDelay(opts: { inSlot: boolean; cardShown: boolean; nextHasCard: boolean; same: boolean }): number {
  if (!opts.inSlot || !opts.cardShown || opts.nextHasCard || opts.same) return 0
  return CARD_HOLD_MS
}
