import { existsSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')

describe('one scrollbar on a story screen (#5281)', () => {
  it('fits the figure column as well as the text column', () => {
    const frame = read('./StoryScreenFrame.tsx')
    expect(frame).toContain('useColumnFit(rightRef, p.active, more || open || !!p.glance, p.right, true)')
    expect(frame).toContain('columnMore || figureMore || more')
  })

  it('puts no screen word and no sound button on the story bar', () => {
    expect(read('./ScopeBar.tsx')).not.toContain('stance-counter')
    expect(read('../../pages/DataStory.tsx')).not.toContain('StorySoundToggle')
    expect(existsSync(new URL('./StorySoundToggle.tsx', import.meta.url))).toBe(false)
  })
})
