// The one short message with Undo (#5593).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { clearNotice, currentNotice, showNotice, undoNotice, UNDO_FAILED } from './notice'

afterEach(() => clearNotice())

describe('one message at a time', () => {
  it('shows the newest, and an old one leaving doesn’t take it away', () => {
    showNotice({ text: 'First' })
    const first = currentNotice()!
    showNotice({ text: 'Second' })
    expect(currentNotice()!.text).toBe('Second')
    clearNotice(first.id)
    expect(currentNotice()!.text).toBe('Second')
    clearNotice()
    expect(currentNotice()).toBeNull()
  })
})

describe('Undo', () => {
  it('takes the message away first, so it can’t be pressed twice', async () => {
    const undo = vi.fn(() => expect(currentNotice()).toBeNull())
    showNotice({ text: 'Saved', undo })
    await undoNotice(currentNotice()!)
    expect(undo).toHaveBeenCalledTimes(1)
    expect(currentNotice()).toBeNull()
  })

  it('says so when it fails', async () => {
    showNotice({ text: 'Saved', undo: () => Promise.reject(new Error('down')) })
    await undoNotice(currentNotice()!)
    expect(currentNotice()!.text).toBe(UNDO_FAILED)
  })
})
