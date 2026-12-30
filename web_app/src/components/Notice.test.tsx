// How the short message with Undo is drawn, how long it stays and where it sits (#5593). There is no DOM here: effects are
// kept and run by the test.
import { readFileSync } from 'node:fs'
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const ran = vi.hoisted(() => ({ effects: [] as (() => void | (() => void))[] }))
vi.mock('react', async (load) => ({
  ...(await load<typeof import('react')>()),
  useEffect: (run: () => void) => ran.effects.push(run),
}))

import { clearNotice, currentNotice, NOTICE_MS, showNotice } from '../lib/notice'
import Notice, { NoticeMessage } from './Notice'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')
const draw = (node: ReactNode) => renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>)

type Props = { 'data-testid'?: string; children?: ReactNode; onClick?: (e: { detail: number }) => void } & Record<string, unknown>
/** The message's own elements, and its effects started. */
function open(): { props: (testid: string) => Props; close: () => void } {
  let tree: ReactNode = null
  const Capture = () => (tree = NoticeMessage({ notice: currentNotice()! }))
  ran.effects.length = 0
  draw(<Capture />)
  const stops = ran.effects.map((run) => run())
  const find = (node: ReactNode, id: string): Props | undefined => {
    if (Array.isArray(node)) return node.map((n) => find(n, id)).find(Boolean)
    if (!isValidElement<Props>(node)) return undefined
    return node.props['data-testid'] === id ? node.props : find(node.props.children, id)
  }
  return { props: (id) => find(tree, id)!, close: () => stops.forEach((stop) => stop?.()) }
}

let dialogs: { contains: () => boolean }[]
beforeEach(() => {
  vi.useFakeTimers()
  dialogs = []
  vi.stubGlobal('document', {
    activeElement: null, body: null, querySelectorAll: () => dialogs, getElementById: () => null, addEventListener: () => {}, removeEventListener: () => {},
  })
})
afterEach(() => {
  clearNotice()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('the message', () => {
  it('is announced, with its link and its Undo', () => {
    showNotice({ text: 'Saved on this device', link: { to: '/settings?section=saved', label: 'View' }, undo: () => {} })
    const html = draw(<Notice />)
    expect(html).toMatch(/^<div role="status" class="notice-at-page"><div class="notice" data-testid="notice"><p>Saved on this device<\/p>/)
    expect(html).toMatch(/<a [^>]*href="\/settings\?section=saved"[^>]*>View<\/a>/)
    expect(html).toContain('data-testid="notice-undo">Undo</button>')
  })

  it('has no Undo when there is nothing to undo, and the place it is announced in is always there', () => {
    expect(draw(<Notice />)).toBe('<div role="status" class="notice-at-page"></div>')
    showNotice({ text: 'You already follow Testville.' })
    expect(draw(<Notice />)).not.toContain('notice-undo')
  })

  it('Undo takes it away and runs once', () => {
    const undo = vi.fn()
    showNotice({ text: 'Saved on this device', undo })
    open().props('notice-undo').onClick!({ detail: 1 })
    expect(undo).toHaveBeenCalledTimes(1)
    expect(currentNotice()).toBeNull()
  })
})

describe('how long it stays', () => {
  it('about 8 seconds', () => {
    expect(NOTICE_MS).toBe(8000)
    showNotice({ text: 'Saved on this device' })
    open()
    vi.advanceTimersByTime(7900)
    expect(currentNotice()).not.toBeNull()
    vi.advanceTimersByTime(200)
    expect(currentNotice()).toBeNull()
  })

  const on = (event: string) => (message.props('notice')[event] as () => void)()
  let message: ReturnType<typeof open>
  it('waits while the reader is on it, with the pointer or the keyboard, then has its 8 seconds', () => {
    for (const [enter, leave] of [['onPointerEnter', 'onPointerLeave'], ['onFocus', 'onBlur']] as const) {
      showNotice({ text: 'Saved on this device' })
      message = open()
      on(enter)
      vi.advanceTimersByTime(60_000)
      expect(currentNotice()).not.toBeNull()
      on(leave)
      vi.advanceTimersByTime(7000)
      expect(currentNotice()).not.toBeNull()
      vi.advanceTimersByTime(1000)
      expect(currentNotice()).toBeNull()
      message.close()
    }
  })

  it('stays for the keyboard on Undo when a pointer passes over it, and for the pointer when the keyboard leaves', () => {
    for (const [stays, enter, leave] of [['onFocus', 'onPointerEnter', 'onPointerLeave'], ['onPointerEnter', 'onFocus', 'onBlur']] as const) {
      showNotice({ text: 'Saved on this device', undo: () => {} })
      message = open()
      on(stays)
      on(enter)
      on(leave)
      vi.advanceTimersByTime(60_000)
      expect(currentNotice()).not.toBeNull()
      message.close()
      clearNotice()
    }
  })

  it('isn’t held by a tap on a phone, which the browser also reports as a mouse that never leaves', () => {
    showNotice({ text: 'Saved on this device' })
    message = open()
    expect(message.props('notice').onMouseEnter).toBeUndefined()
    on('onPointerEnter')
    on('onPointerLeave')
    vi.advanceTimersByTime(8000)
    expect(currentNotice()).toBeNull()
  })

  it('waits behind a dialog that opened over it, such as the town question after signing in', () => {
    showNotice({ text: 'Following Testville. Its weekly email is on.' })
    dialogs = [{ contains: () => false }]
    open()
    vi.advanceTimersByTime(60_000)
    expect(currentNotice()).not.toBeNull()
    dialogs = []
    vi.advanceTimersByTime(8000)
    expect(currentNotice()).toBeNull()
  })

  it('doesn’t wait for the panel it is drawn in (Settings)', () => {
    showNotice({ text: 'Removed from your saved list' })
    dialogs = [{ contains: () => true }]
    open()
    vi.advanceTimersByTime(8000)
    expect(currentNotice()).toBeNull()
  })
})

describe('where it is', () => {
  const css = read('./Notice.css')

  it('sits above the phone’s bottom bars, with controls at least 44 px tall', () => {
    expect(css).toContain('bottom: calc(var(--phone-nav-height, 0px) + var(--page-bar-height, 0px) + 16px)')
    expect(css).toMatch(/\.notice a,\s*\.notice button \{[^}]*min-width: 44px;[^}]*min-height: 44px;/)
    // The bars it makes room for still have these names.
    expect(css).toContain('.story-bottombar')
    expect(css).toContain("[data-testid='record-actions-bar']")
    expect(read('./actions/RecordActions.tsx')).toContain('record-actions-bar')
  })

  it('is on Home as on every other page: once in Layout, and once in each page drawn outside it', () => {
    for (const file of ['./Layout.tsx', '../pages/HomeV9.tsx', '../pages/MapsPage.tsx']) expect(read(file).split('<Notice />'), file).toHaveLength(2)
    expect(read('../pages/ReelsPage.tsx').split('<Notice at="line" />')).toHaveLength(2)
    expect(read('../pages/Settings.tsx').split('<Notice at="panel" />')).toHaveLength(2)
  })

  it('has the bottom of the screen to itself: the new alerts message waits for it', () => {
    const bell = read('./AlertBell.tsx')
    expect(bell).toContain('const waits = useNotice() !== null')
    expect(bell).toContain('{message && allowed && !waits && <AlertMessage')
  })
})
