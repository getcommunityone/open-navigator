/** Website lookup helpers (#2797). */

/** "id,Name, ST" (a batch place line, as sent to Google) -> "Name, ST" for people to read. */
export function placeLabel(line: string): string {
  const i = line.indexOf(',')
  return i < 0 ? line : line.slice(i + 1).trim()
}
