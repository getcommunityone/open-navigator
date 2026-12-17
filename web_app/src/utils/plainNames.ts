/**
 * What the site calls its sections, in plain words (#4257). One list, so a page, its link and its title can't disagree.
 * Display text only: addresses, API fields, lens ids and event names keep their old names.
 */
export const PLAIN_NAMES = {
  /** Was Money Moves (lens `money`). */
  spending: 'Government spending',
  /** Was Show me my money. */
  taxes: 'Where your taxes go',
  /** Was Raised Eyebrows (lens `flags`). It asks for a second look; it never says anyone did wrong. */
  closerLook: 'Meetings worth a closer look',
  /** Was Contested (lens `contested`). */
  disputed: 'Disputed decisions',
  /** Was What's New. It lists meetings, some with no decision yet, so it isn't called decisions. */
  latest: 'Latest meetings',
  /** Was Where towns stand. */
  compare: 'Compare communities',
  /** Was Who spoke up. */
  comments: 'Public comments',
  /** Was Policy questions. */
  issues: 'Issues being decided',
  /** Was Get help here. */
  help: 'Find local help',
  /** Was Data Explorer. */
  explore: 'Explore community data',
} as const
