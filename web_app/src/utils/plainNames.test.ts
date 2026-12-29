import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { PLAIN_NAMES } from './plainNames'

const SRC = join(__dirname, '..')
// Release review v1.0.0-rc.1 (2026-12-18): the Explore path names and the old town lookup names are retired too.
const OLD = /Money Moves|Show me my money|Raised Eyebrows|Where towns stand|Get help here|make you go hmm|Macro Path|Identify Allies|Define Success|Find my town/

function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? sources(join(dir, e.name)) : /\.(tsx?|json)$/.test(e.name) && !/\.test\.tsx?$/.test(e.name) ? [join(dir, e.name)] : [],
  )
}

/** Comments may still say what a thing used to be called; only text a reader could see counts. */
const withoutComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '')

describe('plain names (#4257)', () => {
  it('no page, link or title shows an old section name', () => {
    const left = sources(SRC).filter((f) => !f.endsWith('plainNames.ts') && OLD.test(withoutComments(readFileSync(f, 'utf8'))))
    expect(left.map((f) => f.slice(SRC.length + 1))).toEqual([])
  })

  // Release review v1.0.0-rc.1 (2026-12-18).
  it('has one name each for the license plate topic, the town lookup and the two index pages', () => {
    expect(PLAIN_NAMES.lpr).toBe('License plate cameras')
    expect(PLAIN_NAMES.findTown).toBe('Find your town')
    expect(PLAIN_NAMES.allPlaces).toBe('All places')
    expect(PLAIN_NAMES.allTopics).toBe('All topics')
  })

  // #5510: the Maps tab opens the map explorer, so the explorer carries the tab's name in every link and title.
  it('names the map explorer Maps, as the tab that opens it does', () => {
    expect(PLAIN_NAMES.explore).toBe('Maps')
    const routes = JSON.parse(readFileSync(join(SRC, 'data/seo/routes.json'), 'utf8')).routes as { path: string; title: string }[]
    const titled = (path: string) => routes.find((r) => r.path === path)?.title
    expect(titled('/data-explorer/map/us/2024/median_household_income')).toBe(PLAIN_NAMES.explore)
    expect(routes.filter((r) => r.title === 'Maps').map((r) => r.path)).toEqual(['/data-explorer/map/us/2024/median_household_income'])
    // The search-engine link list in index.html is typed by hand: it has to say the same.
    const html = readFileSync(join(SRC, '..', 'index.html'), 'utf8')
    const item = /"name": "([^"]+)",\s*"url": "https:\/\/www\.communityone\.com\/data-explorer\/map\/us\/2024\/median_household_income"/.exec(html)
    expect(item?.[1]).toBe(PLAIN_NAMES.explore)
    expect(html).not.toContain('Explore community data')
  })

  it('never names a list of decisions as wrongdoing', () => {
    for (const name of Object.values(PLAIN_NAMES)) expect(name).not.toMatch(/corrupt|scandal|suspicious|misconduct|eyebrow/i)
  })

  it('names the minutes lens for what it compares: the minutes and our AI summary (#4567)', () => {
    expect(PLAIN_NAMES.closerLook).toBe('Minutes compared with our video summary')
  })
})
