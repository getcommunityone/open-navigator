/**
 * Tests for the Legislation API client helpers — issue #2894.
 *
 * Tests:
 * - legislationScopeLabel produces the correct human-readable label in all
 *   combinations of type, subtype, state and city.
 */

import { describe, it, expect } from 'vitest'
import {
  legislationScopeLabel,
  type LegislationFacets,
} from './legislation'

const FACETS: LegislationFacets = {
  types: [
    {
      item_type: 'bill',
      label: 'Bills',
      count: 100,
      subtypes: [{ item_subtype: 'bill', label: 'Bill', count: 100 }],
    },
    {
      item_type: 'resolution',
      label: 'Resolutions',
      count: 50,
      subtypes: [
        { item_subtype: 'joint', label: 'Joint resolution', count: 30 },
        { item_subtype: 'simple', label: 'Simple resolution', count: 20 },
      ],
    },
    {
      item_type: 'ordinance',
      label: 'Ordinances',
      count: 20,
      subtypes: [{ item_subtype: 'ordinance', label: 'Ordinance', count: 20 }],
    },
    {
      item_type: 'ballot_measure',
      label: 'Ballot measures',
      count: 10,
      subtypes: [{ item_subtype: 'initiative', label: 'Initiative', count: 10 }],
    },
  ],
}

describe('legislationScopeLabel', () => {
  it('falls back to Legislation when nothing is selected', () => {
    const label = legislationScopeLabel({
      typeFacet: undefined,
      subtypeFacet: undefined,
      state: '',
      city: '',
    })
    expect(label).toBe('Legislation')
  })

  it('uses the type label when only a type is selected', () => {
    const tEntry = FACETS.types.find((t) => t.item_type === 'resolution')!
    const label = legislationScopeLabel({
      typeFacet: tEntry,
      subtypeFacet: undefined,
      state: '',
      city: '',
    })
    expect(label).toBe('Resolutions')
  })

  it('uses the subtype label when both type and subtype are selected', () => {
    const tEntry = FACETS.types.find((t) => t.item_type === 'resolution')!
    const sEntry = tEntry.subtypes.find((s) => s.item_subtype === 'joint')!
    const label = legislationScopeLabel({
      typeFacet: tEntry,
      subtypeFacet: sEntry,
      state: '',
      city: '',
    })
    expect(label).toBe('Joint resolution')
  })

  it('appends state to the label when state is set', () => {
    const tEntry = FACETS.types.find((t) => t.item_type === 'resolution')!
    const sEntry = tEntry.subtypes.find((s) => s.item_subtype === 'joint')!
    const label = legislationScopeLabel({
      typeFacet: tEntry,
      subtypeFacet: sEntry,
      state: 'Alabama',
      city: '',
    })
    expect(label).toBe('Joint resolution in Alabama')
  })

  it('appends city and state when both are set', () => {
    const tEntry = FACETS.types.find((t) => t.item_type === 'ordinance')!
    const label = legislationScopeLabel({
      typeFacet: tEntry,
      subtypeFacet: undefined,
      state: 'Alabama',
      city: 'Tuscaloosa',
    })
    expect(label).toBe('Ordinances in Tuscaloosa, Alabama')
  })

  it('falls back to Legislation with a place when no type is selected', () => {
    const label = legislationScopeLabel({
      typeFacet: undefined,
      subtypeFacet: undefined,
      state: 'Texas',
      city: '',
    })
    expect(label).toBe('Legislation in Texas')
  })
})
