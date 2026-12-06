// Story figures, labels and links the openai concepts share (kept out of the component files for fast refresh).
import { STORY_DEFS, useStoryFigure, type StoryFigure } from './data'
import { scopeQuery, type Scope } from './scope'
import { fmtInt } from './text'

/** The four stories' figures for one scope (a fixed list, so the hooks keep their order). */
export function useStoryFigures(scope: Scope): StoryFigure[] {
  const a = useStoryFigure(STORY_DEFS[0]!, scope)
  const b = useStoryFigure(STORY_DEFS[1]!, scope)
  const c = useStoryFigure(STORY_DEFS[2]!, scope)
  const d = useStoryFigure(STORY_DEFS[3]!, scope)
  return [a, b, c, d]
}

/** "1,235 public meetings discussed Flock and license plate cameras" — the count and its plain label. */
export function countLabel(f: StoryFigure): { n: string; label: string } {
  const n = f.count ?? 0
  return f.def.kind === 'topic'
    ? { n: fmtInt(n), label: `${n === 1 ? 'public meeting' : 'public meetings'} discussed ${f.def.noun}` }
    : { n: fmtInt(n), label: `${n === 1 ? 'local decision mentions' : 'local decisions mention'} ${f.def.noun}` }
}

export function storyHref(f: StoryFigure): string {
  if (f.def.kind === 'topic') return `/stories/${f.def.slug}${scopeQuery(f.shown)}`
  return `/search${scopeQuery(f.shown, { q: f.def.query })}`
}

export interface PillDef {
  key: string
  label: string
}
export const TOPIC_PILLS: PillDef[] = [
  { key: 'data-centers', label: 'Data centers' },
  { key: 'flock', label: 'Flock cameras' },
  { key: 'taxes', label: 'Property taxes' },
  { key: 'healthcare', label: 'Healthcare' },
  { key: 'short-term-rentals', label: 'Short-term rentals' },
  { key: 'guns', label: 'Gun control' },
  { key: 'water-fluoridation', label: 'Water fluoridation' },
  { key: 'pickleball', label: 'Pickleball' },
]

