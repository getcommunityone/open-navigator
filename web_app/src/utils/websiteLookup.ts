/** Website lookup helpers (#2797). */

/** "id,Name, ST" (a batch place line, as sent to Google) -> "Name, ST" for people to read. */
export function placeLabel(line: string): string {
  const i = line.indexOf(',')
  return i < 0 ? line : line.slice(i + 1).trim()
}

/** Text from the clipboard, or null when it can't be read or is empty (#3225). */
export async function readClipboardText(
  clipboard: { readText?: () => Promise<string> } | undefined,
): Promise<string | null> {
  try {
    const text = (await clipboard?.readText?.()) ?? ''
    return text.trim() ? text : null
  } catch {
    return null
  }
}

/** The key's job on the lookup page: g opens Google, v pastes and submits; none while typing or with a modifier (#3225). */
export function lookupKeyAction(e: {
  key: string
  ctrlKey?: boolean
  metaKey?: boolean
  altKey?: boolean
  shiftKey?: boolean
  target?: EventTarget | { tagName?: string; isContentEditable?: boolean } | null
}): 'google' | 'paste' | null {
  if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return null
  const t = e.target as { tagName?: string; isContentEditable?: boolean } | null | undefined
  const tag = t?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || t?.isContentEditable) return null
  if (e.key === 'g') return 'google'
  if (e.key === 'v') return 'paste'
  return null
}

/** The batch to show after submitting `submitted`: the summary's next batch to do, else the one after. */
export function batchAfterSubmit(submitted: number, nextToDo: number | null | undefined): number {
  return nextToDo != null && nextToDo !== submitted ? nextToDo : submitted + 1
}

export const PASTE_FALLBACK = 'Press Ctrl+V here, then Submit'
