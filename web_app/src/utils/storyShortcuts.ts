/** #4256: a story's shortcuts, and the screen each opens: the first of `screens` the story has for its place. */
export interface StoryShortcut {
  id: 'overview' | 'near-me' | 'upcoming' | 'act' | 'sources'
  label: string
  screens: readonly string[]
}

export const SHORTCUT_SCREENS: readonly StoryShortcut[] = [
  { id: 'overview', label: 'Overview', screens: ['overview'] },
  // Not a screen: the story set to the reader's own place.
  { id: 'near-me', label: 'Near me', screens: [] },
  { id: 'upcoming', label: 'Coming up', screens: ['upcoming'] },
  { id: 'act', label: 'Take action', screens: ['next-steps'] },
  // The meetings the story is counted from, each with its recording: "What was said" on a topic story, "Meetings" on data centers.
  { id: 'sources', label: 'Sources', screens: ['said', 'meetings'] },
]
