import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #1567: CSS scroll-snap-type: x proximity snaps small right-edge scroll offsets back to an earlier
// pill's start snap point (e.g. pill 1 at 360px). Aligning any clipped pill to its own start edge
// (pill.left - viewport.left) lands on scroll-snap-align: start and stays idempotent on resize.
const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')

describe('SiteHeader revealSelected (#1567)', () => {
  it('aligns left- or right-clipped pills to their start snap point', () => {
    const match = src.match(/const revealSelected = \(\) => \{[\s\S]*?\n {4}\}/)
    expect(match).not.toBeNull()
    const body = match![0]
    expect(body).toContain('if (pill.left < viewport.left || pill.right > viewport.right)')
    expect(body).toContain('scroll.scrollLeft += Math.floor(pill.left - viewport.left)')
    expect(body).not.toContain('pill.right - viewport.right')
  })

  it('re-runs revealSelected when rowPills or currentTopic changes', () => {
    expect(src).toContain('}, [rowPills, currentTopic, hasTrendPills])')
  })
})
