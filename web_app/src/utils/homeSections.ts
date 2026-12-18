// Home sections that moved to pages of their own (#4138), so every old link still lands on the same content.
const MOVED: Record<string, string> = {
  '#search': '/search',
  '#how-it-works': '/how-it-works',
  '#impact': '/about#impact',
}

/** The new address for an old home anchor, with the place it carried, or null when the section is still on home. */
export function movedHomeSection(hash: string, search = ''): string | null {
  const to = MOVED[hash]
  if (!to) return null
  const [path, anchor] = to.split('#')
  return `${path}${path === '/search' ? search : ''}${anchor ? `#${anchor}` : ''}`
}
