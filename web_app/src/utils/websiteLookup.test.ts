import { describe, expect, it } from 'vitest'
import { placeLabel } from './websiteLookup'

describe('placeLabel (#2797)', () => {
  it('drops the id and keeps the name and state from a batch place line', () => {
    expect(placeLabel('naguabo_municipio_72103,Naguabo Municipio, PR')).toBe('Naguabo Municipio, PR')
  })
  it('keeps a town marker and names with commas after the id', () => {
    expect(placeLabel('delta_3901,Delta town/township, OH')).toBe('Delta town/township, OH')
  })
  it('returns the line unchanged when it has no id', () => {
    expect(placeLabel('Somewhere')).toBe('Somewhere')
  })
})

import { batchAfterSubmit, lookupKeyAction, PASTE_FALLBACK, readClipboardText } from './websiteLookup'

describe('paste and submit helpers (#3225)', () => {
  it('reads the clipboard text', async () => {
    expect(await readClipboardText({ readText: async () => '1,a.gov' })).toBe('1,a.gov')
  })
  it('falls back (null) when the clipboard is blocked, empty or missing', async () => {
    expect(await readClipboardText({ readText: async () => { throw new Error('denied') } })).toBeNull()
    expect(await readClipboardText({ readText: async () => '  \n' })).toBeNull()
    expect(await readClipboardText(undefined)).toBeNull()
    expect(PASTE_FALLBACK).toBe('Press Ctrl+V here, then Submit')
  })
  it('moves to the next batch to do, else the one after', () => {
    expect(batchAfterSubmit(5, 6)).toBe(6)
    expect(batchAfterSubmit(5, 5)).toBe(6)
    expect(batchAfterSubmit(5, null)).toBe(6)
  })
  it('maps g and v, ignoring fields and modifiers', () => {
    expect(lookupKeyAction({ key: 'g', target: { tagName: 'BODY' } })).toBe('google')
    expect(lookupKeyAction({ key: 'v' })).toBe('paste')
    expect(lookupKeyAction({ key: 'x' })).toBeNull()
    for (const tagName of ['INPUT', 'TEXTAREA', 'SELECT']) {
      expect(lookupKeyAction({ key: 'g', target: { tagName } })).toBeNull()
    }
    expect(lookupKeyAction({ key: 'v', target: { isContentEditable: true } })).toBeNull()
    expect(lookupKeyAction({ key: 'v', ctrlKey: true })).toBeNull()
    expect(lookupKeyAction({ key: 'g', metaKey: true })).toBeNull()
  })
})
