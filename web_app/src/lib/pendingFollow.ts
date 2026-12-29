// A follow pressed before signing in (#5593). It is written when the reader presses a sign-in provider, never before, and
// read once when they come back with an account (`hooks/useKeptFollow.ts`). This tab only, for 15 minutes at most: the kind,
// the id, the name and the time, and nothing about the reader.
import type { FollowTargetType } from './follows'

export const PENDING_KEY = 'pending-follow'
export const PENDING_FOR_MS = 15 * 60_000

export interface FollowToKeep {
  type: FollowTargetType
  id: string
  name: string
}

const KINDS: readonly string[] = ['place', 'topic', 'leader'] satisfies FollowTargetType[]

export function rememberFollow(follow: FollowToKeep, now: number = Date.now()): void {
  try {
    window.sessionStorage.setItem(PENDING_KEY, JSON.stringify({ type: follow.type, id: follow.id, name: follow.name, at: now }))
  } catch {
    // Storage refused: they come back to the page and press Follow again.
  }
}

export function forgetFollow(): void {
  try {
    window.sessionStorage.removeItem(PENDING_KEY)
  } catch {
    // Nothing was kept.
  }
}

/** The follow the reader left with, and it is gone from storage. Null when there is none, or it is over 15 minutes old. */
export function takeFollow(now: number = Date.now()): FollowToKeep | null {
  let raw: string | null = null
  try {
    raw = window.sessionStorage.getItem(PENDING_KEY)
  } catch {
    return null
  }
  if (!raw) return null
  forgetFollow()
  try {
    const v = JSON.parse(raw) as Partial<FollowToKeep & { at: number }> | null
    const age = now - Number(v?.at)
    if (!v || !(age >= 0 && age < PENDING_FOR_MS)) return null
    if (typeof v.type !== 'string' || !KINDS.includes(v.type) || typeof v.id !== 'string' || !v.id || typeof v.name !== 'string') return null
    return { type: v.type, id: v.id, name: v.name }
  } catch {
    return null
  }
}
