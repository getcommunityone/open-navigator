import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { NEUTRAL_LINE } from './neutralLine'

// AGENTS.md "Say it on the page" sets the wording; the served constant must match it word for word (#4570).
describe('NEUTRAL_LINE', () => {
  it('matches the line AGENTS.md requires', () => {
    const agents = readFileSync(resolve(__dirname, '../../../AGENTS.md'), 'utf8').replace(/\s+/g, ' ')
    const m = agents.match(/Say it on the page\.\*\*.*?: "(For information and research only\..*?)"/)
    expect(m).not.toBeNull()
    expect(NEUTRAL_LINE).toBe(m![1])
  })

  it('names ballot measures and parties', () => {
    expect(NEUTRAL_LINE).toContain('ballot measures')
    expect(NEUTRAL_LINE).toContain('parties')
  })
})

// #4881: these routes cover legislation, decisions, giving, officials or advocacy, so the line is on the page.
describe('NEUTRAL_LINE on pages the audit found missing it (#4881)', () => {
  const pages = [
    'PeopleFinder.tsx',
    'PersonDetail.tsx',
    'DecisionStancePage.tsx',
    'OrganizationPage.tsx',
    'Efile990Viewer.tsx',
    'DecisionDetail.tsx',
    'MeetingDetail.tsx',
    'town/TownFrontPage.tsx',
    'EventBillDetail.tsx',
    'AdvocacyTopics.tsx',
    'PolicyMap.tsx',
  ]

  // Home shows it in its How it works section (#5340).
  it('Home renders the visible neutrality line through HomeAbout', () => {
    const read = (file: string) => readFileSync(resolve(__dirname, file), 'utf8')
    expect(read('../pages/HomeV9.tsx')).toContain('<HomeAbout />')
    expect(read('../components/home/HomeAbout.tsx')).toMatch(/<p data-neutral-line=""[^>]*>\s*\{NEUTRAL_LINE\}/)
  })

  it.each(pages)('%s renders the visible neutrality line', (file) => {
    const src = readFileSync(resolve(__dirname, `../pages/${file}`), 'utf8')
    expect(src.includes('NEUTRAL_LINE') || src.includes('NeutralLineNote')).toBe(true)
  })
})
