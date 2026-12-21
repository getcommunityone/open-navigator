import { readdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { questionPicture, STORY_PICTURES, storyPicture, TOPIC_PICTURES, topicPicture } from './storyPictures'

const web = resolve(__dirname, '../..')
const decision = (title: string, subject: string | null = null) => storyPicture({ title, subject, source_kind: 'decision' })

describe('story pictures', () => {
  it('has a large and a small picture for each name, and none that nothing uses', () => {
    const files = readdirSync(resolve(web, 'public/story-photos'))
    expect(files.sort()).toEqual(STORY_PICTURES.flatMap((n) => [`${n}.webp`, `${n}-400.webp`]).sort())
  })

  it('has a picture for every curated topic', () => {
    const rows = readFileSync(resolve(web, '../dbt_project/seeds/curated_topics.csv'), 'utf8').split('\n')
    const ids = rows.map((r) => /^\d+,(?:"[^"]*"|[^,]*),([a-z0-9-]+),/.exec(r)?.[1]).filter(Boolean) as string[]
    expect(ids.length).toBeGreaterThan(60)
    expect(ids.filter((id) => !TOPIC_PICTURES[id])).toEqual([])
  })

  it('has a scene to make each picture from', () => {
    const maker = readFileSync(resolve(web, '../packages/llm/src/llm/gemini/story_pictures.py'), 'utf8')
    expect([...maker.matchAll(/^ {4}"([a-z-]+)": "/gm)].map((m) => m[1]).sort()).toEqual([...STORY_PICTURES].sort())
  })

  it("goes by the title's own words, the most specific first", () => {
    expect(decision('Druid City Brewing conditional use permit for bar-restaurant use', 'Zoning and Land Use')).toBe('bars-and-restaurants')
    expect(decision('Rezoning for a data center', 'Zoning and Land Use')).toBe('data-centers')
    expect(decision('Purchase of a fire truck', 'Fiscal and Budget Management')).toBe('fire-and-ambulance')
    expect(decision('Library parking lot repaving')).toBe('libraries')
  })

  it("isn't fooled by the name of a street, an industrial park or a hot dog stand", () => {
    const zoning = 'Zoning and Land Use'
    expect(decision('709 High Street fraternity request continued', zoning)).toBe('zoning-and-land-use')
    expect(decision('Contract for University Boulevard improvements', 'Infrastructure')).toBe('construction')
    expect(decision('Hot dog stand request for 2810 Harper Avenue', zoning)).toBe('zoning-and-land-use')
    expect(decision('Industrial park lot sale', 'Economic Development')).toBe('shops-and-business')
    expect(decision('Street resurfacing contract approved', 'Fiscal and Budget Management')).toBe('streets-and-traffic')
  })

  it('falls back to the broad subject, then to city hall', () => {
    expect(decision('Approval of agreement 24-118', 'Utilities and Public Works')).toBe('water-and-sewer')
    expect(decision('Approval of agreement 24-118', 'Public Safety and Infrastructure')).toBe('public-safety')
    expect(decision('Approval of agreement 24-118', 'Governance and Administrative Policy')).toBe('city-hall')
    expect(decision('Approval of agreement 24-118')).toBe('city-hall')
  })

  it('gives a meeting its topic picture when matched, and falls back to public-meeting otherwise (#4977)', () => {
    expect(storyPicture({ title: 'Parks Board', subject: null, source_kind: 'meeting' })).toBe('parks')
    expect(storyPicture({ title: 'Tuscaloosa Community Development Meeting', subject: null, source_kind: 'meeting' })).toBe('shops-and-business')
    expect(storyPicture({ title: 'Tuscaloosa City Council Certifies District 5 Special Election', subject: null, source_kind: 'meeting' })).toBe('city-hall')
    expect(storyPicture({ title: 'Tuscaloosa Administration Committee Meeting', subject: null, source_kind: 'meeting' })).toBe('public-meeting')
  })

  it("gives a question a drawing by its own words, then its theme (#4359)", () => {
    const q = (canonical_text: string, primary_theme: string | null) => questionPicture({ canonical_text, primary_theme })
    expect(q('Should we allow new data centers?', 'economic_development')).toBe('data-centers')
    expect(q('Should we allow short-term rentals?', 'housing')).toBe('housing')
    expect(q('Should police use automated license plate readers?', 'public_safety')).toBe('street-cameras')
    expect(q('How should courts be staffed?', 'public_safety')).toBe('public-safety')
    // A police badge would say something about immigration that the question doesn't.
    expect(q('Should the jurisdiction cooperate with federal immigration enforcement?', 'public_safety')).toBe('city-hall')
    expect(q('Demolition Ordered for 504 33rd Avenue', 'Utilities and Public Works')).toBe('construction')
    expect(q('[No title given by state]', '__unthemed__')).toBe('city-hall')
  })

  it('gives a topic its own drawing, and an older theme one by its name', () => {
    expect(topicPicture({ query_id: 'license-plate-readers', name: 'Flock and license plate readers' })).toBe('street-cameras')
    expect(topicPicture({ query_id: 'boating-and-beaches', name: 'Boating and beaches' })).toBe('city-hall')
    expect(topicPicture({ query_id: null, name: 'Parks and recreation' })).toBe('parks')
  })
})
