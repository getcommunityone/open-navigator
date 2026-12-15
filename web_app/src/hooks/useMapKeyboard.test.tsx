import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { nextMapKey, pointerLeaveKeepsPlace, useMapKeyboard, westToEast } from './useMapKeyboard'

describe('nextMapKey (#1146)', () => {
  const keys = ['WA', 'TX', 'NY']
  it('moves left and right, wrapping', () => {
    expect(nextMapKey(keys, 'WA', 'ArrowRight')).toBe('TX')
    expect(nextMapKey(keys, 'NY', 'ArrowRight')).toBe('WA')
    expect(nextMapKey(keys, 'WA', 'ArrowLeft')).toBe('NY')
  })
  it('starts at an end when nothing is shown, and Home/End jump to the ends', () => {
    expect(nextMapKey(keys, null, 'ArrowRight')).toBe('WA')
    expect(nextMapKey(keys, null, 'ArrowLeft')).toBe('NY')
    expect(nextMapKey(keys, 'TX', 'Home')).toBe('WA')
    expect(nextMapKey(keys, 'TX', 'End')).toBe('NY')
  })
  it('leaves Up/Down to the page so a focused map still scrolls', () => {
    expect(nextMapKey(keys, 'TX', 'ArrowUp')).toBeNull()
    expect(nextMapKey(keys, 'TX', 'ArrowDown')).toBeNull()
    expect(nextMapKey([], null, 'ArrowRight')).toBeNull()
  })
})

describe('pointerLeaveKeepsPlace (#1177)', () => {
  it('keeps the keyboard place when the pointer leaves, and hides a card the pointer opened', () => {
    expect(pointerLeaveKeepsPlace(true)).toBe(true)
    expect(pointerLeaveKeepsPlace(false)).toBe(false)
  })
})

describe('westToEast', () => {
  it('orders areas by the centre of their dots', () => {
    const dots = [{ x: 9, y: 0 }, { x: 1, y: 0 }, { x: 3, y: 0 }, { x: 5, y: 0 }]
    const ids = ['NY', 'WA', 'WA', null]
    expect(westToEast(dots, (i) => ids[i] ?? null)).toEqual(['WA', 'NY'])
  })
})

describe('useMapKeyboard focus', () => {
  /** One render of the hook, its map props kept for the test to call. */
  const setup = () => {
    const setActive = vi.fn()
    let props: { onFocus: () => void; onPointerDown: () => void } | null = null
    function Probe() {
      props = useMapKeyboard({ keys: ['WA', 'AL', 'NY'], active: null, setActive, initial: 'AL', describe: (k) => k, noun: 'state' }).svgProps
      return null
    }
    renderToStaticMarkup(<Probe />)
    return { setActive, props: props! }
  }
  it('starts keyboard focus on the page’s own area', () => {
    const { setActive, props } = setup()
    props.onFocus()
    expect(setActive).toHaveBeenCalledWith('AL')
  })
  it('does not pick the page’s area when a tap or click focuses the map (the phone button bug)', () => {
    const { setActive, props } = setup()
    props.onPointerDown()
    props.onFocus()
    expect(setActive).not.toHaveBeenCalled()
    // The next keyboard focus still starts on it.
    props.onFocus()
    expect(setActive).toHaveBeenCalledWith('AL')
  })
  it('a press that focused nothing does not skip a later keyboard focus', () => {
    vi.useFakeTimers()
    try {
      const { setActive, props } = setup()
      props.onPointerDown()
      vi.advanceTimersByTime(5000)
      props.onFocus()
      expect(setActive).toHaveBeenCalledWith('AL')
    } finally {
      vi.useRealTimers()
    }
  })
})

describe('useMapKeyboard keyed (#1277)', () => {
  it('starts not keyed and returns pointed()', () => {
    let out: { keyed: boolean; pointed: () => void } | null = null
    function Probe() {
      out = useMapKeyboard({ keys: ['WA'], active: null, setActive: () => {}, describe: (k) => k, noun: 'state' })
      return null
    }
    renderToStaticMarkup(<Probe />)
    expect(out!.keyed).toBe(false)
    expect(typeof out!.pointed).toBe('function')
  })
})
