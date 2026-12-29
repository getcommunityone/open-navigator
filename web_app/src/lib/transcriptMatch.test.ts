import { describe, expect, it } from 'vitest'
import { extractKeywords, findBestMatch, findItemStart, isConfidentMatch, type Cue } from './transcriptMatch'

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

describe('isConfidentMatch (#5377)', () => {
  it('rejects weak 2-word and generic low-overlap collisions', () => {
    const cues = meeting({
      600: 'juvenile justice incentive grant contract revisions and discussion brought back',
      1200: 'we are looking at a potential lawsuit if issues are not resolved quickly',
      1800: 'department economic development vehicle budget',
      2400: 'property owner legal tax status paid in full',
    })

    const generic1 = 'The ordinance revisions will be brought back for a first reading at a future meeting after further review and discussion.'
    const kw1 = extractKeywords(generic1)
    expect(isConfidentMatch(findBestMatch(cues, kw1), kw1.length)).toBe(false)

    const generic2 = 'The committee is concerned about the lack of progress and the potential consequences if these issues are not resolved quickly.'
    const kw2 = extractKeywords(generic2)
    expect(isConfidentMatch(findBestMatch(cues, kw2), kw2.length)).toBe(false)

    const generic3 = 'The economic development department will continue its work in attracting businesses.'
    const kw3 = extractKeywords(generic3)
    expect(isConfidentMatch(findBestMatch(cues, kw3), kw3.length)).toBe(false)

    const generic4 = 'The county attorney will pursue all legal paths to clean up the property and recover costs from the owner.'
    const kw4 = extractKeywords(generic4)
    expect(isConfidentMatch(findBestMatch(cues, kw4), kw4.length)).toBe(false)
  })

  it('keeps genuine multi-keyword clusters and high-coverage short financial items', () => {
    const cues = meeting({
      900: 'awarding bid for reconstruction of the flagpole park lift station rehab project',
      1500: 'putting a fishing station on Walden Park for anglers',
    })

    const decision = 'The City Council awarded the bid for the reconstruction of the Flagpole Park Lift Station to Winona Mechanical Incorporated.'
    const kwDec = extractKeywords(decision)
    const mDec = findBestMatch(cues, kwDec)
    expect(mDec?.startSeconds).toBe(900)
    expect(isConfidentMatch(mDec, kwDec.length)).toBe(true)

    const fin = 'Walden Park fishing station'
    const kwFin = extractKeywords(fin)
    const mFin = findBestMatch(cues, kwFin)
    expect(mFin?.startSeconds).toBe(1500)
    expect(isConfidentMatch(mFin, kwFin.length)).toBe(true)
  })

  it('returns false for null or empty keyword count', () => {
    expect(isConfidentMatch(null, 5)).toBe(false)
    expect(isConfidentMatch({ startSeconds: 10, cueIndex: 0, keywords: ['a', 'b', 'c', 'd'], windowIndices: [0], score: 30 }, 0)).toBe(false)
  })
})
