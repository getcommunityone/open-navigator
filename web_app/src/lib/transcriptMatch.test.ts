import { describe, expect, it } from 'vitest'
import { findItemStart, type Cue } from './transcriptMatch'

// A made-up meeting: small talk every 5 seconds, with the lines under test put in at their times.
function meeting(lines: Record<number, string>, seconds = 3600): Cue[] {
  const cues: Cue[] = []
  for (let t = 0; t < seconds; t += 5) cues.push({ start: t, text: lines[t] ?? 'thank you very much for being here' })
  return cues
}

const ITEM = 'New street sweeper purchase approved. The council approved a street sweeper from Elgin, replacing a 2018 model.'

describe('findItemStart (#5367)', () => {
  it('starts where the item opens, not at the motion later on', () => {
    const cues = meeting({
      1200: 'all in favor say aye. motion carries.',
      1210: 'next item is the street sweeper purchase',
      1215: 'this Elgin sweeper is replacing the 2018 model',
      1400: 'I move we approve the Elgin street sweeper',
    })
    const start = findItemStart(cues, ITEM)?.startSeconds
    expect(start).toBeGreaterThanOrEqual(1200)
    expect(start).toBeLessThanOrEqual(1210)
  })

  it('gives up when nothing says an item opens there', () => {
    const cues = meeting({
      1210: 'I like the street sweeper purchase',
      1215: 'this Elgin sweeper is replacing the 2018 model',
    })
    expect(findItemStart(cues, ITEM)).toBeNull()
  })

  it('gives up when two parts of the meeting fit as well', () => {
    const said = 'next item is the street sweeper purchase, an Elgin replacing the 2018 model'
    expect(findItemStart(meeting({ 300: said, 2400: said }), ITEM)).toBeNull()
  })

  it('gives up when the item was already being discussed', () => {
    const cues = meeting({
      1000: 'the street sweeper purchase is replacing our Elgin',
      1210: 'moving on to the street sweeper purchase',
      1215: 'this Elgin sweeper is replacing the 2018 model',
    })
    expect(findItemStart(cues, ITEM)).toBeNull()
  })

  it('gives up when a near-identical item comes next and fits better', () => {
    const cues = meeting({
      1200: 'item number 6 demolition of the northeast structure at 2806 Short 18th Street',
      1260: 'item number 7 demolition of the northwest structure at 2808 Short 18th Street',
    })
    expect(findItemStart(cues, 'Demolition of the northwest structure at 2808 Short 18th Street')).toBeNull()
  })

  it('gives up when the item is barely mentioned, or there is no transcript', () => {
    expect(findItemStart(meeting({ 1210: 'next item, the street' }), ITEM)).toBeNull()
    expect(findItemStart([], ITEM)).toBeNull()
    expect(findItemStart(meeting({}), '')).toBeNull()
  })
})
