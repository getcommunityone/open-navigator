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

/**
 * #3479: whether the home page should fetch data-centers map, caption, timeline and quote paths. When another topic is
 * shown, those requests wait (the card for that topic fetches its own paths). The topics that are not shown wait.
 */
export function homeDataCenterQueriesActive(asked: string): boolean {
  return !showsOtherStory(asked)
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

/** Pages whose subject is topics; hidden on `/` and `/stories` (the index hub already lists every topic card) so desktop and phone match (#4138, #5116, #5143). */
export function showsTopicRow(pathname: string): boolean {
  const path = pathname.replace(/\/+$/, '') || '/'
  return path.startsWith('/stories/') || ['/challenge', '/browse-topics'].some((p) => path === p || path.startsWith(`${p}/`))
}

/**
 * #2687 (owner, 8 Dec 2026): a header topic pill switches the home story in place (#1536, `preventScrollReset`), so a
 * reader somewhere else on the page would see nothing change. The click takes them to the headline and map, which are
 * under the town box since #4138.
 */
export function scrollToStoryForTopic(doc: Pick<Document, 'getElementById'>, reducedMotion: boolean): void {
  doc.getElementById('data-stories')?.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' })
}
