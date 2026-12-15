// The loading kit's words (#3687). `what` is a plain noun phrase a reader would use ("the batch jobs"), never a table,
// endpoint or component name. Rules: web_docs/docs/development/loading-states.md.

/** After this long a load is slow, and the page says so in one line. */
export const SLOW_AFTER_MS = 2500

export const loadingText = (what: string): string => `Loading ${what}…`

export const loadErrorText = (what: string): string => `${what.charAt(0).toUpperCase()}${what.slice(1)} could not be loaded right now.`

/** For a button at work: it keeps its label and width, dims, and can't be pressed twice. */
export function busyProps(busy: boolean, className = ''): { 'aria-busy': true | undefined; disabled: boolean; className: string } {
  return { 'aria-busy': busy || undefined, disabled: busy, className: [className, busy ? 'ld-busy' : ''].filter(Boolean).join(' ') }
}
