// Which story the home hero shows (#1350): carried by ?topic=<slug> (the legacy ?story= still reads), data centers by default.
export const DEFAULT_STORY = 'data-centers'

/** The story asked for in the URL: `topic` wins over the legacy `story`; '' when neither is present. */
export function askedStory(sp: URLSearchParams): string {
  return sp.get('topic') ?? sp.get('story') ?? ''
}

/**
 * #2439: whether the home card shows a story other than data centers. `askedStory` is '' with no `?topic=`, which means
 * the default story (data centers), so '' is not "another story": reading it as one idled the data-centers reading and
 * left the national map grey.
 */
export function showsOtherStory(asked: string): boolean {
  return asked !== '' && asked !== DEFAULT_STORY
}

/** The params with the story set: the default story carries no param, and the legacy `story` is dropped. */
export function withStory(prev: URLSearchParams, slug: string): URLSearchParams {
  const n = new URLSearchParams(prev)
  n.delete('story')
  if (slug === DEFAULT_STORY) n.delete('topic')
  else n.set('topic', slug)
  return n
}

/** The next tab index for a key in a horizontal tablist of `n` tabs, or null when the key is not one of ours. */
export function tabKeyTarget(key: string, current: number, n: number): number | null {
  if (n <= 0) return null
  if (key === 'ArrowRight') return (current + 1) % n
  if (key === 'ArrowLeft') return (current - 1 + n) % n
  if (key === 'Home') return 0
  if (key === 'End') return n - 1
  return null
}

/**
 * #2687 (owner, 8 Dec 2026): a header topic pill switches the home story in place (#1536, `preventScrollReset`), so a
 * reader scrolled down would see nothing change. The click takes them back to the top, where the headline and map are.
 */
export function scrollToTopForTopic(win: { scrollTo: (options: ScrollToOptions) => void }, reducedMotion: boolean): void {
  win.scrollTo({ top: 0, behavior: reducedMotion ? 'auto' : 'smooth' })
}
