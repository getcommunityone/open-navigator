/**
 * A story's basis line split for reading (owner, 2026-12-04: "I don't think most humans will read this wall of
 * numbers"): the first sentence shows under the title, the rest waits behind "How we counted". A sentence ends at a full
 * stop followed by a space and a capital letter, so "U.S." and "2.5" are not cut.
 */
export function splitBasis(text: string | null | undefined): { lead: string; rest: string } {
  const t = (text ?? '').trim()
  if (!t) return { lead: '', rest: '' }
  const m = /[a-z0-9)%]\.\s+(?=[A-Z])/.exec(t)
  if (!m) return { lead: t, rest: '' }
  const cut = m.index + m[0].trimEnd().length
  return { lead: t.slice(0, cut), rest: t.slice(cut).trim() }
}
