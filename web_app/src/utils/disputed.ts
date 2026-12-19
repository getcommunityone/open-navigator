/** Returns true when a decision's metadata indicates a genuinely disputed vote or competing views without a unanimous vote. */
export function isDisputedMetadata(md?: Record<string, unknown> | null): boolean {
  if (!md) return false
  const num = (v: unknown) => (v == null || v === 'null' ? NaN : Number(v))
  const vy = num(md.votes_yes)
  const vn = num(md.votes_no)
  const hasVote = (Number.isFinite(vy) || Number.isFinite(vn)) && !(vy === 0 && vn === 0)
  if (hasVote) {
    return (Number.isFinite(vy) ? vy : 0) > 0 && (Number.isFinite(vn) ? vn : 0) > 0
  }
  const cv = num(md.competing_views_count)
  return Number.isFinite(cv) && cv >= 2
}
