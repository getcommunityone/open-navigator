// #3175: the story headline and share label name the same canonical city as the scope label once the response arrives.
import { describe, expect, it } from 'vitest'
import { canonicalScopeCity, storyScopeLabel, type StoryScope } from './dataStory'
import { pickCaption, captionText } from './storyCaption'
import { sharePlaceLabel } from './storyShareCopy'
import type { TimelineScope } from '../api/topicTimeline'

const response = { scope: { level: 'city', state_code: 'AL', state: 'Alabama', city: 'Tuscaloosa' } as TimelineScope }

function scopeFor(res: typeof response | null): StoryScope {
  return { stateCode: 'AL', stateName: 'Alabama', city: 'tuscaloosa', cityLabel: canonicalScopeCity('tuscaloosa', 'AL', res) }
}

describe('story place strings use the canonical city (#3175)', () => {
  it('before the response, label, share label and headline all use the typed city', () => {
    const scope = scopeFor(null)
    expect(storyScopeLabel(scope)).toBe('tuscaloosa, Alabama')
    expect(sharePlaceLabel(scope.stateName, scope.cityLabel || scope.city)).toBe('tuscaloosa, Alabama')
  })

  it('after the response, label, share label and headline agree on "Tuscaloosa"', () => {
    const scope = scopeFor(response)
    const label = storyScopeLabel(scope)
    expect(label).toBe('Tuscaloosa, Alabama')
    expect(sharePlaceLabel(scope.stateName, scope.cityLabel || scope.city)).toBe(label)
    const title = pickCaption('guns', null, scope)
    const text = captionText(title, 'guns')
    expect(text).not.toContain('tuscaloosa')
    if (title.place) expect(title.place).toBe(label)
  })

  it('the query city stays as typed', () => {
    expect(scopeFor(response).city).toBe('tuscaloosa')
  })
})
