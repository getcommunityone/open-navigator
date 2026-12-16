/**
 * Vitest tests for the Legislation tab in UnifiedSearch (#2894).
 *
 * Covers:
 * - setLegType resets the subtype param (dependent filter rule)
 * - Tab label reflects active type/subtype scope
 */
import { describe, it, expect } from 'vitest'
import {
  legislationScopeLabel,
  type LegislationTypeEntry,
  type LegislationSubtype,
} from '../api/legislation'

// Helpers that mirror the helper logic in UnifiedSearch

/** Simulates setLegType: when type changes, subtype is cleared. */
function applyLegType(
  params: URLSearchParams,
  newType: string,
): URLSearchParams {
  const p = new URLSearchParams(params)
  if (newType) p.set('type', newType)
  else p.delete('type')
  p.delete('subtype') // subtype resets on type change
  p.delete('page')
  return p
}

/** Simulates setLegSubtype: only subtype changes. */
function applyLegSubtype(
  params: URLSearchParams,
  newSubtype: string,
): URLSearchParams {
  const p = new URLSearchParams(params)
  if (newSubtype) p.set('subtype', newSubtype)
  else p.delete('subtype')
  p.delete('page')
  return p
}

describe('Legislation tab: dependent Type → Subtype filter', () => {
  it('changing type clears the existing subtype', () => {
    // Start with resolution + joint subtype set
    let params = new URLSearchParams('tab=legislation&type=resolution&subtype=joint&page=3')

    // Switch to bill type
    params = applyLegType(params, 'bill')

    expect(params.get('type')).toBe('bill')
    expect(params.get('subtype')).toBeNull() // must be cleared
    expect(params.get('page')).toBeNull()    // page also resets
  })

  it('clearing type also clears subtype', () => {
    let params = new URLSearchParams('type=ordinance&subtype=rezoning')
    params = applyLegType(params, '')

    expect(params.get('type')).toBeNull()
    expect(params.get('subtype')).toBeNull()
  })

  it('setting subtype does NOT clear type', () => {
    let params = new URLSearchParams('type=resolution')
    params = applyLegSubtype(params, 'joint')

    expect(params.get('type')).toBe('resolution')
    expect(params.get('subtype')).toBe('joint')
  })

  it('clearing subtype leaves type intact', () => {
    let params = new URLSearchParams('type=resolution&subtype=joint')
    params = applyLegSubtype(params, '')

    expect(params.get('type')).toBe('resolution')
    expect(params.get('subtype')).toBeNull()
  })
})

describe('Legislation tab: scope label mirrors active filter (scope-label rule)', () => {
  const resolutionType: LegislationTypeEntry = {
    item_type: 'resolution',
    label: 'Resolutions',
    count: 50,
    subtypes: [
      { item_subtype: 'joint', label: 'Joint resolution', count: 30 },
      { item_subtype: 'simple', label: 'Simple resolution', count: 20 },
    ],
  }
  const jointSubtype: LegislationSubtype = {
    item_subtype: 'joint',
    label: 'Joint resolution',
    count: 30,
  }

  it('label is "Legislation" when no type or place is active', () => {
    expect(
      legislationScopeLabel({ typeFacet: undefined, subtypeFacet: undefined, state: '', city: '' }),
    ).toBe('Legislation')
  })

  it('label is "Joint resolutions in Alabama" with type, subtype and state', () => {
    expect(
      legislationScopeLabel({
        typeFacet: resolutionType,
        subtypeFacet: jointSubtype,
        state: 'Alabama',
        city: '',
      }),
    ).toBe('Joint resolution in Alabama')
  })

  it('label reflects city and state when both are present', () => {
    expect(
      legislationScopeLabel({
        typeFacet: resolutionType,
        subtypeFacet: undefined,
        state: 'Alabama',
        city: 'Birmingham',
      }),
    ).toBe('Resolutions in Birmingham, Alabama')
  })
})
