// How a home lens picks the cards it shows (#1879), in a reader's words. Mirrors the ORDER BY in
// api/routes/lenses.py: contested = conflict DESC (opposing views raised), then interestingness; flags = anomaly
// score DESC. Stated so a reader knows the examples are chosen by a rule, not by hand.
export const LENS_ORDER_RULE: Record<'contested' | 'flags', string> = {
  contested: 'Most opposing views first.',
  flags: 'Most unusual first.',
}

/** The rule line for a lens, joined after the window note when there is one. */
export function lensRuleLine(id: 'contested' | 'flags', windowNote: string | null): string {
  return windowNote ? `${windowNote} ${LENS_ORDER_RULE[id]}` : LENS_ORDER_RULE[id]
}
