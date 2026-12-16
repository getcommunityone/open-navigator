/** "Numbers from 5:20 PM. Updating…", with the day when it isn't today (#3903). */
export function savedSummaryNote(generatedAt: string, now: Date = new Date()): string {
  const at = new Date(generatedAt)
  if (Number.isNaN(at.getTime())) return 'Saved numbers. Updating…'
  const time = at.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
  const day =
    at.toDateString() === now.toDateString()
      ? ''
      : `${at.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })}, `
  return `Numbers from ${day}${time}. Updating…`
}
