import { describe, expect, it } from 'vitest'
import { FOLDED, foldEmptyWrappers } from './useColumnFit'

/** A small stand-in for a DOM element: enough for foldEmptyWrappers (no DOM library in these tests). */
interface FakeEl {
  nodeType: number
  tag: string
  children: FakeEl[]
  classList: { contains: (c: string) => boolean; add: (c: string) => void }
  matches: (sel: string) => boolean
  querySelectorAll: () => FakeEl[]
}

function el(tag: string, cls: string[] = [], children: FakeEl[] = []): FakeEl {
  const classes = new Set(cls)
  return {
    nodeType: 1,
    tag,
    children,
    classList: { contains: (c) => classes.has(c), add: (c) => void classes.add(c) },
    matches: (sel) => sel.split(',').map((s) => s.trim()).includes(tag),
    querySelectorAll: () => [],
  }
}

const all = (root: FakeEl): FakeEl[] => root.children.flatMap((c) => [c, ...all(c)])
const shown = (e: HTMLElement) => !e.classList.contains(FOLDED)

function column(rowsFolded: boolean[]) {
  const rows = rowsFolded.map((f) => el('li', f ? [FOLDED] : []))
  const list = el('ol', [], rows)
  const heading = el('h3')
  const across = el('div', ['stance-title-across'], [heading, list])
  const left = el('div', [], [across])
  // Document order, as querySelectorAll('.stance-title-across, ol') returns it.
  left.querySelectorAll = () => all(left).filter((n) => n === across || n.tag === 'ol')
  return { left, across, list, heading }
}

describe('foldEmptyWrappers (#4503)', () => {
  it('folds "Across the U.S." with its heading when every point under it is folded', () => {
    const { left, across, list } = column([true, true])
    foldEmptyWrappers(left as unknown as HTMLElement, shown)
    expect(list.classList.contains(FOLDED)).toBe(true)
    expect(across.classList.contains(FOLDED)).toBe(true)
  })

  it('keeps the heading and its box while one point still shows', () => {
    const { left, across, list } = column([false, true])
    foldEmptyWrappers(left as unknown as HTMLElement, shown)
    expect(list.classList.contains(FOLDED)).toBe(false)
    expect(across.classList.contains(FOLDED)).toBe(false)
  })
})
