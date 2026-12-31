import { describe, expect, it } from 'vitest'
import { findWords, sayWords, topicKey, topicName, topicWords } from './topicWords'

const says = (text: string, topic: string) => findWords([text], topicWords(topic))[0]?.map(([a, b]) => text.slice(a, b)) ?? null

describe('the words a topic is looked for by (#5835)', () => {
  it('takes them from the topic’s own name only', () => {
    expect(topicWords('Zoning And Land Use')).toEqual(['zoning', 'land use'])
    expect(topicWords('Water And Wastewater Management')).toEqual(['water', 'wastewater'])
    expect(topicWords('Personnel Matters')).toEqual(['personnel'])
    expect(topicWords('Land Use Planning')).toEqual(['land use'])
    // Too general alone, so the whole phrase.
    expect(topicWords('Public Safety')).toEqual(['public safety'])
    expect(topicWords('Neighborhood Planning')).toEqual(['neighborhood planning'])
    expect(topicWords('Economic Development')).toEqual(['economic development'])
  })

  it('finds singular, plural, hyphens and a longer word, and nothing that only looks alike', () => {
    expect(says('Two short-term rentals and a short term rental', 'Short Term Rentals')).toEqual(['short-term rentals', 'short term rental'])
    expect(says('The rezoning was tabled', 'Zoning Regulation')).toEqual(['rezoning'])
    expect(says('Stormwater, wastewater and groundwater', 'Water Management')).toEqual(['Stormwater', 'wastewater', 'groundwater'])
    expect(says('Rapid rehousing', 'Affordable Housing And Housing')).toEqual(['rehousing'])
    expect(says('Homeless services', 'Homelessness')).toEqual(['Homeless'])
    expect(says('The library opened', 'Libraries And Literacy')).toEqual(['library'])
    expect(says('Some parts of it', 'Arts And Culture')).toBeNull()
    expect(says('We parked downtown', 'Parks and Recreation')).toBeNull()
    expect(says('The motion carries', 'Procedural')).toBeNull()
  })

  it.each([
    ['Yakima has worldclass agriculture', 'Arts And Culture'],
    ['the site selection committee', 'Election Procedures'],
    ['illegal dumping', 'Legal Affairs'],
    ['immigrant families', 'Grant Management'],
    ['managing and encouraging', 'Aging Services'],
    ['constraining the budget', 'Training'],
    ['highlighting the plan', 'Lighting'],
    ['the warehousing district', 'Housing'],
    ['environmental health', 'Mental Health Awareness'],
  ])('does not find a word inside another one: “%s” is not %s', (text, topic) => {
    expect(says(text, topic)).toBeNull()
  })

  it('drops "ness" for homelessness only, and finds more than one business', () => {
    expect(says('It went well', 'Wellness')).toBeNull()
    expect(says('A wellness room', 'Wellness Programs')).toEqual(['wellness'])
    expect(says('She was fit to serve', 'Fitness')).toBeNull()
    expect(says('Homelessness is up', 'Homeless Services')).toEqual(['Homelessness'])
    expect(says('It was busy', 'Small Business')).toBeNull()
    expect(says('A small business and small businesses', 'Small Business')).toEqual(['small business', 'small businesses'])
  })

  it('still finds those words where they stand alone', () => {
    expect(says('the culture grant', 'Arts And Culture')).toEqual(['culture'])
    expect(says('an election, then legal advice', 'Elections')).toEqual(['election'])
    expect(says('Mental health first', 'Mental Health Awareness')).toEqual(['Mental health'])
  })

  it('follows a phrase captions cut over two lines, and not one cut between two speakers', () => {
    const lines = ['the land', 'use plan', 'thank you']
    expect(findWords(lines, ['land use'], true)).toEqual([[[4, 8]], [[0, 3]], null])
    expect(findWords(lines, ['land use'])).toEqual([null, null, null])
  })

  it('names one topic one way', () => {
    expect(topicName('Parks And Recreation')).toBe('Parks and Recreation')
    expect(topicKey('Short-Term Rentals')).toBe(topicKey('short term rentals'))
    expect(topicKey('Parks & Recreation')).toBe(topicKey('Parks And Recreation'))
    expect(sayWords(['zoning', 'land use'])).toBe('“zoning” or “land use”')
  })
})
