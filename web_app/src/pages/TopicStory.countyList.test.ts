import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #1978: topic stories work like the Data Center Story. A county click lists its meetings (StoryCountyMap's onTown
// path, with meetingsTopic set by TopicCountyMap); an onDrill would take precedence and skip the list.
describe('topic story county click (#1978)', () => {
  const src = readFileSync(new URL('./TopicStory.tsx', import.meta.url), 'utf8')
  const map = readFileSync(new URL('../components/stance/TopicCountyMap.tsx', import.meta.url), 'utf8')
  it('passes onTown, not onDrill, to the county map', () => {
    const call = src.slice(src.indexOf('<TopicCountyMap'), src.indexOf('/>', src.indexOf('<TopicCountyMap')))
    expect(call).toContain('onTown=')
    expect(call).not.toContain('onDrill=')
  })
  it('the county map turns the meetings list on when it gets onTown', () => {
    expect(map).toContain('meetingsTopic={onTown ? topicId : undefined}')
  })
})
