import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createDebouncedParamSync } from './hooks'

describe('createDebouncedParamSync (#894)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('keeps all 20 characters typed at 30ms intervals without triggering parent URL commits mid-burst', () => {
    const commits: string[] = []
    let shown = ''
    const ctrl = createDebouncedParamSync(
      '',
      (v) => commits.push(v),
      (v) => {
        shown = v
      },
      250,
    )

    const target = 'north-carolina-south'
    expect(target.length).toBe(20)
    let typed = ''
    for (const ch of target) {
      typed += ch
      ctrl.onChange(typed)
      vi.advanceTimersByTime(30)
    }

    // All 20 chars are immediately reflected locally, and zero URL commits fired during the burst
    // (so sibling matrix sections never re-render per keystroke).
    expect(shown).toBe(target)
    expect(ctrl.getValue()).toBe(target)
    expect(commits).toEqual([])

    // Once typing pauses past the debounce interval, one single URL commit fires.
    vi.advanceTimersByTime(250)
    expect(commits).toEqual([target])
  })

  it('flushes immediately on blur and does not double-commit', () => {
    const commits: string[] = []
    const ctrl = createDebouncedParamSync('', (v) => commits.push(v), () => {}, 250)

    ctrl.onChange('alabama')
    expect(commits).toEqual([])
    ctrl.flush()
    expect(commits).toEqual(['alabama'])

    vi.advanceTimersByTime(500)
    expect(commits).toEqual(['alabama'])
  })

  it('syncs external URL changes (back/forward) while ignoring stale echoes during local edits', () => {
    const commits: string[] = []
    let shown = 'texas'
    const ctrl = createDebouncedParamSync(
      'texas',
      (v) => commits.push(v),
      (v) => {
        shown = v
      },
      250,
    )

    // Back/forward navigation updates local state when idle.
    ctrl.syncFromUrl('georgia')
    expect(shown).toBe('georgia')

    // Local typing is not overwritten by a stale URL sync arriving mid-edit.
    ctrl.onChange('florida')
    ctrl.syncFromUrl('georgia')
    expect(shown).toBe('florida')

    // Commit writes to URL; URL echoing back the committed value leaves state intact.
    ctrl.flush()
    expect(commits).toEqual(['florida'])
    ctrl.syncFromUrl('florida')
    expect(shown).toBe('florida')

    // Subsequent external clear (e.g. Back button) clears the box.
    ctrl.syncFromUrl('')
    expect(shown).toBe('')
  })
})
