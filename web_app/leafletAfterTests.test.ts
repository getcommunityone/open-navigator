import { describe, expect, it } from 'vitest'
import { isLeafletWithoutWindow } from './leafletAfterTests'

describe('the map library loading after a test (#5972)', () => {
  const at = (file: string) => `ReferenceError: window is not defined\n    at ${file}:230:19`
  it('lets go of leaflet without a window, and of nothing else', () => {
    const message = 'window is not defined'
    expect(isLeafletWithoutWindow({ message, stack: at('/x/node_modules/leaflet/dist/leaflet-src.js') })).toBe(true)
    expect(isLeafletWithoutWindow({ message, stack: at('/x/src/pages/Home.tsx') })).toBe(false)
    expect(isLeafletWithoutWindow({ message: 'boom', stack: at('/x/node_modules/leaflet/dist/leaflet-src.js') })).toBe(false)
    expect(isLeafletWithoutWindow({ message })).toBe(false)
  })
  it('a map that loads with nobody waiting does not fail the run', async () => {
    void import('leaflet')
    await new Promise((done) => setTimeout(done, 300))
  })
})
