import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { contentStillBelow, noteColumnMutation } from './useColumnFit'

const line = { nodeType: 1, classList: { contains: (name: string) => name === 'stance-more-below' } }
const content = { nodeType: 1, classList: { contains: () => false } }

describe('More below does not retrigger its own check (#4084)', () => {
  it('the line appearing or disappearing does not trigger another check', () => {
    let checks = 0
    const check = () => {
      checks += 1
    }
    noteColumnMutation([{ addedNodes: [line], removedNodes: [] }], check)
    noteColumnMutation([{ addedNodes: [], removedNodes: [line] }], check)
    expect(checks).toBe(0)
  })

  it('a content change, including one beside the line, still triggers a check', () => {
    let checks = 0
    const check = () => {
      checks += 1
    }
    noteColumnMutation([{ addedNodes: [content], removedNodes: [] }], check)
    noteColumnMutation([{ addedNodes: [line, content], removedNodes: [] }], check)
    noteColumnMutation([{ addedNodes: [], removedNodes: [] }], check)
    expect(checks).toBe(3)
  })

  it('showing the line does not hide it, and the end of the column does', () => {
    // 20px of real overflow. A 30px line on top of that is still the same overflow.
    expect(contentStillBelow(120, 100, 0, 0)).toBe(true)
    expect(contentStillBelow(150, 100, 0, 30)).toBe(true)
    // Scrolled to the content's end, or the column already fits: the line stays off.
    expect(contentStillBelow(200, 100, 92, 0)).toBe(false)
    expect(contentStillBelow(108, 100, 0, 0)).toBe(false)
  })

  it('both column observers use that gate, and the fold keeps the line', () => {
    const fit = readFileSync(new URL('./useColumnFit.ts', import.meta.url), 'utf8')
    const frame = readFileSync(new URL('./StoryScreenFrame.tsx', import.meta.url), 'utf8')
    expect(fit).toContain('noteColumnMutation(records, schedule)')
    expect(frame).toContain('noteColumnMutation(records, check)')
    expect(fit).toContain('.stance-more-below')
  })
})
