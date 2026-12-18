import { describe, expect, it } from 'vitest'
import { localRecordType } from './localRecordType'

describe('localRecordType (#4427)', () => {
  it('capitalises a lower-case type', () => expect(localRecordType('resolution')).toBe('Resolution'))
  it('keeps a type as given', () => expect(localRecordType('Ordinance Amendment')).toBe('Ordinance Amendment'))
  it('says Local decision when there is no type', () => {
    expect(localRecordType(null)).toBe('Local decision')
    expect(localRecordType('  ')).toBe('Local decision')
  })
})

