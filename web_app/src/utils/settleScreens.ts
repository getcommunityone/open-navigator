/**
 * Which screens a story keeps, decided once (#1757). On a wide screen the pinned layout can't have one screen taken out
 * (see `actsKey`), so every change to the set rebuilds every screen. Rather than drop screens one at a time as their
 * requests answer, the story holds its full list until every request that decides it has answered, then drops the empty
 * ones in a single step. If a slow request keeps the story waiting past `SETTLE_LIMIT_MS`, it commits what is known and
 * allows one more step when the rest answers: a screen that stays is built at most twice.
 */
export const SETTLE_LIMIT_MS = 2500

export interface SettleState {
  /** `hold`: show everything. `timed`: committed once at the time limit. `final`: committed for good. */
  stage: 'hold' | 'timed' | 'final'
  /** The ids committed, or null while holding. */
  ids: string[] | null
}

export const SETTLE_START: SettleState = { stage: 'hold', ids: null }

export interface SettleInput {
  /** The ids the gate keeps right now (the empty ones already left out). */
  keptIds: string[]
  /** True when every request that decides the set has answered. */
  ready: boolean
  /** True once the time limit has passed. */
  timedOut: boolean
}

/** The next state. Pure: the same state object comes back when nothing changes. */
export function settleScreens(state: SettleState, input: SettleInput): SettleState {
  if (state.stage === 'final') return state
  if (input.ready) return { stage: 'final', ids: input.keptIds }
  if (state.stage === 'hold' && input.timedOut) return { stage: 'timed', ids: input.keptIds }
  return state
}

/** The ids to build: everything while holding, else what was committed. */
export function settledIds(state: SettleState, holdIds: string[]): string[] {
  return state.ids ?? holdIds
}
