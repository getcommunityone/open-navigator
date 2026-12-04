/**
 * Whether an address is one story's page (`/stories/<id>`), not the list of stories (#1764). A story has its own bar for
 * the place and the topic, so on a phone the site header does not draw its row of topic chips there: the row repeated that
 * bar and took 52px from every screen of the story.
 */
export function isStoryPage(pathname: string): boolean {
  return /^\/stories\/[^/]+/.test(pathname)
}
