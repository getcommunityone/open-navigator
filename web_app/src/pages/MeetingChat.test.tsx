// Release review v1.0.0-rc.1 (2026-12-18): signed out, the chat panel leads with contact (no sign-in needed) rather
// than a sign-in wall. The chat itself still needs sign-in (#1049).
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({
  value: { isAuthenticated: false, isLoading: false, login: (() => {}) as (p: string, r?: string) => void },
}))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))
vi.mock('../components/meeting-chat/MeetingChatRuntime', () => ({
  MeetingChatRuntimeProvider: ({ children }: { children: unknown }) => children,
}))
vi.mock('../components/meeting-chat/MeetingChatThread', () => ({ MeetingChatThread: () => <div data-testid="chat-thread" /> }))
vi.mock('../components/meeting-chat/MeetingChatSidebar', () => ({ MeetingChatSidebar: () => null }))

import MeetingChat from './MeetingChat'

const render = () =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={['/chat']}>
      <MeetingChat />
    </MemoryRouter>,
  )

describe('Chat & Contact (release review)', () => {
  it('signed out: Email us and corrections come before the sign-in buttons', () => {
    auth.value = { ...auth.value, isAuthenticated: false }
    const html = render()
    const email = html.indexOf('data-testid="chat-email-us"')
    expect(email).toBeGreaterThan(-1)
    expect(html).toContain('Email a person, no sign-in needed.')
    expect(html).toMatch(/<a[^>]*href="\/corrections"[^>]*>Ask for a correction or removal<\/a>/)
    expect(email).toBeLessThan(html.indexOf('Continue with'))
    expect(html).not.toContain('data-testid="chat-thread"')
  })

  it('signed in: the chat thread shows, and the signed-out contact block does not', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render()
    expect(html).toContain('data-testid="chat-thread"')
    expect(html).not.toContain('data-testid="chat-email-us"')
  })
})
