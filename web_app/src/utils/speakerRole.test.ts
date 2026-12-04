import { describe, expect, it } from 'vitest'
import { ROLE_NOT_ON_RECORD, speakerRole } from './speakerRole'

describe('speakerRole (#1675)', () => {
  it.each([
    ['Resident', 'resident', 'Resident'],
    ['Not stated', 'unknown', ROLE_NOT_ON_RECORD],
    ['Advocacy group', 'advocacy', 'Advocacy group'],
    ['Applicant or developer', 'applicant', 'Applicant or developer'],
    ['Business owner', 'other', 'Business owner'],
    ['Other', 'other', 'Other'],
    ['Expert', 'other', 'Expert'],
  ])('maps the served value %s', (served, kind, label) => {
    expect(speakerRole(served)).toEqual({ kind, label })
  })
  it('reads a missing role as unknown', () => {
    for (const v of [null, undefined, '', '   ', 'unknown', 'N/A']) expect(speakerRole(v)).toEqual({ kind: 'unknown', label: ROLE_NOT_ON_RECORD })
  })
  it('ignores case and extra space', () => {
    expect(speakerRole('  RESIDENT ').kind).toBe('resident')
    expect(speakerRole('not   STATED').kind).toBe('unknown')
    expect(speakerRole('advocacy GROUP').kind).toBe('advocacy')
  })
  it('tolerates the obvious variants', () => {
    expect(speakerRole('Applicant').kind).toBe('applicant')
    expect(speakerRole('Developer').kind).toBe('applicant')
    expect(speakerRole('Local resident').kind).toBe('resident')
    expect(speakerRole('Mayor')).toEqual({ kind: 'official', label: 'Official · Mayor' })
    expect(speakerRole('Council member')).toEqual({ kind: 'official', label: 'Official · Council member' })
    expect(speakerRole('Commissioner').kind).toBe('official')
    expect(speakerRole('Official')).toEqual({ kind: 'official', label: 'Official' })
    expect(speakerRole('City staff')).toEqual({ kind: 'staff', label: 'Staff · City staff' })
    expect(speakerRole('Staff')).toEqual({ kind: 'staff', label: 'Staff' })
  })
  it('keeps the served words for a kind it does not know, never guessing', () => {
    expect(speakerRole('Retired teacher')).toEqual({ kind: 'other', label: 'Retired teacher' })
    expect(speakerRole('Zorp')).toEqual({ kind: 'other', label: 'Zorp' })
  })
  // A role is read from the whole served value. A word inside a longer phrase proves nothing: "Resident, former mayor"
  // is a resident, and a private person is never drawn as an official or as staff because a word matched.
  it.each([
    'Resident, former mayor',
    'Former council member',
    'Former mayor',
    'Retired city clerk',
    'Resident (city staff spouse)',
    "Developer's neighbor",
    'Neighbor of the developer',
    'Local advocate for the applicant',
    'Wife of a commissioner',
    'Candidate for mayor',
    'Skateboard club',
  ])('keeps the served words for "%s", which only mentions a kind', (served) => {
    expect(speakerRole(served)).toEqual({ kind: 'other', label: served })
  })
  it('still reads a whole value that names a kind, with a place before it', () => {
    expect(speakerRole('City resident').kind).toBe('resident')
    expect(speakerRole('County resident').kind).toBe('resident')
    expect(speakerRole('Community member').kind).toBe('resident')
    expect(speakerRole('City council member')).toEqual({ kind: 'official', label: 'Official · City council member' })
    expect(speakerRole('Councilmember').kind).toBe('official')
    expect(speakerRole('Mayor Pro Tem').kind).toBe('official')
    expect(speakerRole('School board member').kind).toBe('official')
    expect(speakerRole('County commissioner').kind).toBe('official')
    expect(speakerRole('City manager')).toEqual({ kind: 'staff', label: 'Staff · City manager' })
    expect(speakerRole('Town clerk').kind).toBe('staff')
    expect(speakerRole('Planning staff').kind).toBe('staff')
    expect(speakerRole('Petitioner').kind).toBe('applicant')
    expect(speakerRole('Advocate').kind).toBe('advocacy')
  })
  it('leaves a mixed value as the served words', () => {
    expect(speakerRole('Resident and business owner')).toEqual({ kind: 'other', label: 'Resident and business owner' })
    expect(speakerRole('Student')).toEqual({ kind: 'other', label: 'Student' })
  })
})
