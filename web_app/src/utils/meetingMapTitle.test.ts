import { describe, expect, it } from 'vitest'
import { MEASURES, type MeasureId } from './meetingMeasures'
import { meetingMapTitle } from './meetingMapTitle'
import { MEETING_TOPICS } from './meetingTopics'

const dc = MEETING_TOPICS[0]!
const safety = MEETING_TOPICS.find((t) => t.slug === 'traffic-safety')!
const base = { topic: dc, measure: 'came_up' as MeasureId, tied: 1, among: 'states' as const, place: 'the United States' }

describe('meetingMapTitle (#5631)', () => {
  it('leads with the topic and says where it comes up most', () => {
    expect(meetingMapTitle({ ...base, top: { name: 'District of Columbia', value: 8.41 } })).toBe('Data centers come up most in District of Columbia meetings: 8.4%')
    expect(meetingMapTitle({ ...base, topic: safety, among: 'counties', place: 'Alabama', top: { name: 'Chilton County', value: 19 } })).toBe('Traffic safety comes up most in Chilton County meetings: 19%')
  })

  it('says how many places share the top figure, and never names one of them', () => {
    expect(meetingMapTitle({ ...base, tied: 3, top: { name: 'Ohio', value: 10 } })).toBe('Data centers come up most in 3 states, in 10% of meetings each')
  })

  it('says a side of the question picked, in the public’s name', () => {
    const top = { name: 'New York', value: 80 }
    expect(meetingMapTitle({ ...base, measure: 'against', question: 'allow a data center here', top })).toBe('Allow a data center here? The public spoke against most often in New York, 80% of the meetings we’ve read')
    expect(meetingMapTitle({ ...base, measure: 'passed', top: { name: 'District of Columbia', value: 92 } })).toBe('Data centers: votes passed most often in the District of Columbia, 92% of votes')
  })

  it('makes no claim with nothing to compare', () => {
    expect(meetingMapTitle({ ...base, top: null, place: 'Alabama' })).toBe('Data centers: too few recorded meetings in Alabama to compare places')
    expect(meetingMapTitle({ ...base, measure: 'for', top: null, place: 'Alabama' })).toBe('Data centers: too little on record in Alabama to compare places')
    expect(meetingMapTitle({ ...base, measure: 'for', nobody: true, top: { name: 'Ohio', value: 0 } })).toBe('Data centers: no public speaker spoke for in the meetings we’ve read')
  })

  it('never uses the measure’s own label or the words of the old titles', () => {
    for (const measure of Object.keys(MEASURES) as MeasureId[])
      for (const topic of MEETING_TOPICS) {
        const t = meetingMapTitle({ ...base, topic, measure, top: { name: 'Ohio', value: 50 } })
        expect(t).not.toMatch(/^(Came up|Spoke|Votes|No side)|highest/)
        expect(t).toContain(topic.label)
        expect(t).toContain('Ohio')
      }
  })
})
