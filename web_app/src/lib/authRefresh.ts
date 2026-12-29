/**
 * Does a failed read of the account sign the person out? (#5514, #5518)
 *
 * Only when the server says the token is no longer good (401 or 403). A server problem or a dropped connection keeps the
 * token, on the first read of a visit as on a refresh after a change: at most the person looks signed out for that visit,
 * and the next one reads the account again.
 *
 * @param status the response's status, or null when no answer came (offline)
 */
export function failedReadSignsOut(status: number | null): boolean {
  return status === 401 || status === 403
}
