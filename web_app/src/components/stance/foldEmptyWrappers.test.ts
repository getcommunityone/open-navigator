import { describe, expect, it } from 'vitest'
import { FOLDED, foldEmptyWrappers } from './useColumnFit'

/** A small stand-in for a DOM element: enough for foldEmptyWrappers (no DOM library in these tests). */
function el(tag: string, cls: string[] = [], children: ReturnType<typeof el>[] = []) {
  const classes = new Set(cls)
  const node = {
    nodeType: 1,
    tag,
    children,
    classList: { contains: (c: string) => classes.has(c), add: (c: string) => void classes.add(c) },
    matches: (sel: string) => sel.split(',').map((s) => s.trim()).includes(tag),
    querySelectorAll: () => [] as unknown[],
  }
  return node
}

const all = (root: ReturnType<typeof el>): ReturnType<typeof el>[] => root.children.flatMap((c) => [c, ...all(c)])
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
