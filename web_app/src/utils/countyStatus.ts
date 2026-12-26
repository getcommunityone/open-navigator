/**
 * The status line under a drilled state's meeting map. "Came up" counts counties with recorded meetings; the other
 * measures need meetings read, so their counties are counted as read (#5385).
 */
export function countyStatus(place: string, counties: number, measure: string): string {
  const what = measure === 'came_up' ? 'recorded meetings' : 'meetings read'
  return `${place} · ${counties} ${counties === 1 ? 'county' : 'counties'} with ${what}`
}
