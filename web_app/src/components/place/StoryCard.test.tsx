import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const css = readFileSync(new URL('./StoryCard.css', import.meta.url), 'utf8')

function ruleBody(selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const match = css.match(new RegExp(`${escaped}\\s*\\{([^}]*)\\}`))
  expect(match, `missing CSS rule for ${selector}`).not.toBeNull()
  return match![1]!
}

describe('StoryCard readability and label wrapping (#5347)', () => {
  it('never truncates category labels with ellipsis or nowrap', () => {
    const subject = ruleBody('.story-card__subject')
    expect(subject).not.toContain('text-overflow')
    expect(subject).not.toContain('nowrap')
    expect(subject).not.toContain('overflow: hidden')
    expect(subject).toContain('overflow-wrap: break-word')
  })

  it('lets the kicker wrap onto a second line when labels are long', () => {
    const kicker = ruleBody('.story-card__kicker')
    expect(kicker).toContain('flex-wrap: wrap')
  })

  it('keeps the text overlay dark enough for white text at every gradient stop and stretches full height', () => {
    const text = ruleBody('.story-card__text')
    expect(text).toContain('z-index: 1')
    expect(text).toContain('min-height: 100%')
    const alphas = [...text.matchAll(/rgba\(\s*10\s*,\s*20\s*,\s*30\s*,\s*([0-9.]+)\s*\)/g)].map((m) => Number(m[1]))
    expect(alphas.length).toBeGreaterThanOrEqual(2)
    for (const alpha of alphas) {
      expect(alpha).toBeGreaterThanOrEqual(0.75)
    }
    const card = ruleBody('.story-card')
    expect(card).toContain('align-items: stretch')
  })
})
