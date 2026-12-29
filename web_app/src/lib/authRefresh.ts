/**
 * Does a failed read of the account sign the person out? (#5514)
 *
 * The first read of a visit does, whatever went wrong, as before. A refresh after a change (Settings, a town pick)
 * signs out only when the server says the token is no longer good (401 or 403): a server problem or a dropped
 * connection leaves the person signed in.
 *
 * @param status the response's status, or null when no answer came (offline)
 * @param refresh true for a refresh after a change, false for the first read of a visit
 */
export function failedReadSignsOut(status: number | null, refresh: boolean): boolean {
  if (!refresh) return true
  return status === 401 || status === 403
}
