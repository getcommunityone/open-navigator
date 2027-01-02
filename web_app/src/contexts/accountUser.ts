/**
 * The signed-in reader as the pages use it, from what `GET /api/auth/me` sends (#6090).
 *
 * The API calls the reader's number `user_id` and the pages ask for `user.id`. Read as it came, `id` was always missing, and
 * everything kept under it (My block, their alerts) was never asked for.
 */
import type { components } from '../lib/api.types'

export type AccountAnswer = components['schemas']['UserResponse']
/** Kept in the tab by an older version of the page, an answer can already have `id`. */
type Kept = Partial<AccountAnswer> & { id?: number }

export function accountUser<U extends { id: number }>(answer: AccountAnswer | Kept): U {
  const id = answer.user_id ?? (answer as Kept).id
  return { ...answer, id } as unknown as U
}
