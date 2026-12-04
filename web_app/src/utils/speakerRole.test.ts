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
})
