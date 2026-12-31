// Home cards with a time filter (#1877): a card with nothing in its default window widens on its own
// (past month -> 3 months -> year -> all time) and says which window it shows. Never invents data: if no window has
// anything, the caller shows an honest empty state.

/** The ladder a card widens along. `auto` is resolved by the API; if it is still empty the next step is all time. */
export const WINDOW_LADDER = ['month', 'quarter', 'year', 'all'] as const

const LABEL: Record<string, string> = {
  month: 'the past month',
  quarter: 'the past 3 months',
  year: 'the past year',
  fiveyear: 'the past 5 years',
  all: 'all time',
}

/** The words for a window ("the past year"); null for `auto`/unknown. */
export function windowLabel(w: string | null | undefined): string | null {
  return (w && LABEL[w]) || null
}

/** Every window to try, narrowest first, starting at `start`. */
export function windowsToTry(start: string): string[] {
  if (start === 'auto') return ['auto', 'all']
  const i = (WINDOW_LADDER as readonly string[]).indexOf(start)
  if (i >= 0) return WINDOW_LADDER.slice(i) as unknown as string[]
  if (start === 'fiveyear') return ['fiveyear', 'all']
  return [start]
}

export interface Widened<T> {
  data: T
  /** The window that was asked for first. */
  requested: string
  /** The window the data covers (`auto` when nothing wider was needed). */
  window: string
  widened: boolean
}

/**
 * Fetch at `start`; while the result is empty, try the next wider window. A failure on the first request is thrown (so
 * the caller can retry and then say what failed); a failure on a wider step falls back to the empty result in hand.
 * `resolved` reads the window `auto` stood for, so an empty `auto` goes on to the next wider one, not straight to all time.
 */
export async function fetchWidening<T>(
  start: string,
  fetchFor: (window: string) => Promise<T>,
  isEmpty: (data: T) => boolean,
  resolved?: (data: T) => string | undefined,
): Promise<Widened<T>> {
  let steps = windowsToTry(start)
  let last: Widened<T> | null = null
  for (let i = 0; i < steps.length; i++) {
    let data: T
    try {
      data = await fetchFor(steps[i])
    } catch (err) {
      if (!last) throw err
      return last
    }
    last = { data, requested: start, window: steps[i], widened: i > 0 }
    if (!isEmpty(data)) return last
    const stoodFor = i === 0 && start === 'auto' ? resolved?.(data) : undefined
    if (stoodFor && stoodFor !== 'auto') steps = ['auto', ...windowsToTry(stoodFor).slice(1)]
  }
  return last as Widened<T>
}

/**
 * The line that says which window a widened card shows, e.g. "Nothing in the past month, showing the past year."
 * Null when the card did not widen (or the window is not known).
 */
export function widenedNote(requested: string, shown: string | null | undefined, widened: boolean): string | null {
  if (!widened) return null
  const to = windowLabel(shown)
  if (!to) return null
  const from = windowLabel(requested)
  return `${from ? `Nothing in ${from}` : 'Nothing recent'} — showing ${to}.`
}

/** React Query options for a home card: one automatic retry after a short pause, so only a second failure is an error. */
export const HOME_CARD_QUERY = { retry: 1, retryDelay: 1500 } as const

export type CardState = 'loading' | 'error' | 'empty' | 'ready'

/**
 * What a card shows. A request that is still pending or retrying is `loading` (a slow request that later succeeds never
 * flips to an error); `error` only once the retry has failed and there is nothing to show.
 */
export function cardState(q: { isPending: boolean; isError: boolean; hasData: boolean; empty: boolean }): CardState {
  if (q.hasData) return q.empty ? 'empty' : 'ready'
  if (q.isError) return 'error'
  if (q.isPending) return 'loading'
  return q.empty ? 'empty' : 'ready'
}
