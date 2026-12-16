/** "Numbers from 5:20 PM. Updating…", with the day when it isn't today (#3903). */
export function savedSummaryNote(
  generatedAt: string,
  updateFailed = false,
  now: Date = new Date(),
): string {
  const next = updateFailed ? "Couldn't update them. Reload the page to try again." : 'Updating…'
  const at = new Date(generatedAt)
  if (Number.isNaN(at.getTime())) return `Saved numbers. ${next}`
  const time = at.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
  const day =
    at.toDateString() === now.toDateString()
      ? ''
      : `${at.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })}, `
  return `Numbers from ${day}${time}. ${next}`
}
