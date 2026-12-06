import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// #1567: CSS scroll-snap-type: x proximity snaps small right-edge scroll offsets back to an earlier
// pill's start snap point (e.g. pill 1 at 360px). Aligning right-clipped pills that fit inside the
// viewport to their own start edge (pill.left - viewport.left) lands on scroll-snap-align: start.
const src = readFileSync(resolve(__dirname, 'SiteHeader.tsx'), 'utf8')

describe('SiteHeader revealSelected (#1567)', () => {
  it('aligns right-clipped pills that fit the viewport to their start snap point', () => {
    const match = src.match(/const revealSelected = \(\) => \{[\s\S]*?\n {4}\}/)
    expect(match).not.toBeNull()
    const body = match![0]
    expect(body).toContain('pill.right > viewport.right')
    expect(body).toContain('pill.width <= viewport.width')
    expect(body).toContain('Math.floor(pill.left - viewport.left)')
    expect(body).toContain('Math.ceil(pill.right - viewport.right)')
  })

  it('re-runs revealSelected when rowPills or currentTopic changes', () => {
    expect(src).toContain('}, [rowPills, currentTopic])')
  })
})
