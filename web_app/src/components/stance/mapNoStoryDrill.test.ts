import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #2332 (owner, 2026-12-07, on #1252): "The latest version should not drill down to story at all from map should work like
// the Data Explorer." A map click zooms the map in place (`map_state`); the story is only ever opened by a separate link.
const read = (rel: string) => readFileSync(new URL(rel, import.meta.url), 'utf8')
const county = read('./StoryCountyMap.tsx')
const screen = read('./StoryScreenView.tsx')
const topic = read('../../pages/TopicStory.tsx')
const dataStory = read('../../pages/DataStory.tsx')

/** Every `<StoryStatesMap …/>` element in a file, props included. */
const statesMaps = (src: string) => [...src.matchAll(/<StoryStatesMap\b[\s\S]*?\/>/g)].map((m) => m[0])

describe('no story map click opens or narrows a story (#2332)', () => {
  it("a town ring's click opens its county's place list, never onTown", () => {
    const ring = county.match(/const open = \(\) => \(([^\n]*)\)\n/)
    expect(ring).not.toBeNull()
    expect(ring![1]).not.toMatch(/onTown\(/)
    // #2450: the ring also narrows the county's meeting pager to that town; it still never calls onTown.
    expect(ring![1]).toMatch(/clickCounty\(g\.county(, g\.place\.jurisdiction_id)?\)/)
    expect(county).toMatch(/'Show the places in its county'/)
    expect(county).not.toMatch(/Narrow the story to it/)
  })

  it('onTown is still offered only from the place list buttons', () => {
    const calls = [...county.matchAll(/onTown\(/g)].length
    expect(calls).toBe(1)
    expect(county).toMatch(/onClick=\{\(\) => onTown\(townName\(t\)\)\}/)
  })

  it("the topic story's national map drills in place (onMapState), like the home cards and story screens", () => {
    for (const src of [topic, screen]) {
      const maps = statesMaps(src)
      expect(maps.length).toBeGreaterThan(0)
      for (const m of maps) expect(m).toMatch(/onMapState=\{mapDrill\.open\}/)
    }
  })

  it("the topic story's county map follows map_state, with the story a separate link", () => {
    expect(topic).toMatch(/const mapState = mapDrill\.state \?\? stateCode/)
    expect(topic).toMatch(/<MapDrillBar stateCode=\{mapState\}[^>]*storyHref=\{storyHref\(mapState\)\}/)
    expect(topic).toMatch(/onPickState=\{\(code\) => \(code \? mapDrill\.open\(code\) : mapToCountry\(\)\)\}/)
    expect(topic).toMatch(/onTown=\{mapOnly \? undefined :/)
  })

  it('a new story place resets the map drill, so the map follows it', () => {
    for (const src of [topic, dataStory]) {
      const apply = src.match(/const applyPlace = useCallback\([\s\S]*?\n {2}\)\n/)
      expect(apply).not.toBeNull()
      expect(apply![0]).toMatch(/\.delete\(MAP_STATE_PARAM\)/)
    }
  })

  it('choosing a state on a story screen county map moves the map, not the story', () => {
    expect(screen).toMatch(/onPickState=\{\(code\) => \(code \|\| mapOnly \? mapDrill\.open\(code\) :/)
  })
})
