/**
 * What the site calls its sections, in plain words (#4257). One list, so a page, its link and its title can't disagree.
 * Display text only: addresses, API fields, lens ids and event names keep their old names.
 */
export const PLAIN_NAMES = {
  /** Was Money Moves (lens `money`). */
  spending: 'Government spending',
  /** Was Show me my money. */
  taxes: 'Where your taxes go',
  /** Was Raised Eyebrows, then "Meetings worth a closer look", then "Minutes that differ from the video" (lens `flags`).
   *  It compares the official minutes with our AI summary of the recording (#4440, #4567); it never says anyone did wrong. */
  closerLook: 'Minutes compared with our video summary',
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
  /** Was Data Explorer, then Explore community data. The Maps tab opens it, so it carries the tab's name (#5429, #5510). */
  explore: 'Maps',
  /** Was Flock and license plate readers (tile and story titles); one company's name doesn't title the topic. */
  lpr: 'License plate cameras',
  /** Was Find my town, Pick your town: one name for the town lookup everywhere. */
  findTown: 'Find your town',
  /** Was Places: the list of every place, not a lookup. */
  allPlaces: 'All places',
  /** Was Topics in the footer: the index of topics, next to Data stories (the guided view). */
  allTopics: 'All topics',
} as const
