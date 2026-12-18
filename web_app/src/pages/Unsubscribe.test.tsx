import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import Unsubscribe, {
  INVALID_LINK,
  UnsubscribeView,
  confirmUnsubscribe,
  fetchUnsubscribe,
  unsubscribeContentType,
  unsubscribeState,
  unsubscribeToken,
  type UnsubscribeInfo,
} from './Unsubscribe'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

const mockedGet = vi.mocked(api.get)
const mockedPost = vi.mocked(api.post)

// Synthetic place and token: not a real reader's link.
const TOKEN = 'dGVzdA.c2ln'
const PLACE: UnsubscribeInfo = {
  scope: 'place',
  target_id: 'test_place_al',
  label: 'Testville',
  what: 'Our Town Weekly for Testville',
  stopped: false,
}

function render(entry: string | { pathname: string; state?: unknown }, seed: (qc: QueryClient) => void = () => {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  seed(qc)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/unsubscribe" element={<Unsubscribe />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Unsubscribe page (#3576)', () => {
  beforeEach(() => {
    mockedGet.mockReset()
    mockedPost.mockReset()
  })

  it('shows what the link stops and one button', () => {
    const html = render(`/unsubscribe?token=${TOKEN}`, (qc) => qc.setQueryData(['unsubscribe', TOKEN], PLACE))
    expect(html).toContain('Stop Our Town Weekly for Testville?')
    expect(html.match(/<button/g)).toHaveLength(1)
    expect(html).toContain('Unsubscribe')
  })

  it('keeps working once the token has moved from the address bar into history state', () => {
    const html = render({ pathname: '/unsubscribe', state: { unsubscribeToken: TOKEN } }, (qc) =>
      qc.setQueryData(['unsubscribe', TOKEN], PLACE),
    )
    expect(html).toContain('Stop Our Town Weekly for Testville?')
    expect(unsubscribeToken(new URLSearchParams(`token=${TOKEN}`), null)).toBe(TOKEN)
    expect(unsubscribeToken(new URLSearchParams(''), { unsubscribeToken: TOKEN })).toBe(TOKEN)
    expect(unsubscribeToken(new URLSearchParams(''), null)).toBe('')
  })

  it('says a link already stopped is stopped, with no button', () => {
    const html = render(`/unsubscribe?token=${TOKEN}`, (qc) =>
      qc.setQueryData(['unsubscribe', TOKEN], { ...PLACE, stopped: true }),
    )
    expect(html).toContain("You won&#x27;t get Our Town Weekly for Testville any more.")
    expect(html).not.toContain('<button')
  })

  it('shows the plain message for a bad link or no token', () => {
    const bad = render(`/unsubscribe?token=${TOKEN}`, (qc) => qc.setQueryData(['unsubscribe', TOKEN], null))
    const none = render('/unsubscribe')
    for (const html of [bad, none]) {
      expect(html).toContain('This link isn&#x27;t valid; sign in to change your email settings')
      expect(html).toContain('href="/settings"')
      expect(html).not.toContain('<button')
    }
  })

  it('confirms after the button', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <UnsubscribeView state="done" info={{ ...PLACE, stopped: true }} />
      </MemoryRouter>,
    )
    expect(html).toContain('unsubscribed')
    expect(html).toContain("You won&#x27;t get Our Town Weekly for Testville any more.")
  })

  it('picks the screen from the check and the button', () => {
    const base = { token: TOKEN, checking: false, checkFailed: false, info: PLACE, confirmed: undefined }
    expect(unsubscribeState(base)).toBe('ready')
    expect(unsubscribeState({ ...base, token: '' })).toBe('no-token')
    expect(unsubscribeState({ ...base, checking: true, info: undefined })).toBe('loading')
    expect(unsubscribeState({ ...base, info: null })).toBe('invalid')
    expect(unsubscribeState({ ...base, checkFailed: true, info: undefined })).toBe('error')
    expect(unsubscribeState({ ...base, confirmed: { ...PLACE, stopped: true } })).toBe('done')
    expect(unsubscribeState({ ...base, confirmed: null })).toBe('invalid')
  })

  it('asks the API with the token and treats a 400 as an invalid link', async () => {
    mockedGet.mockResolvedValueOnce({ data: PLACE, status: 200, statusText: 'OK' })
    await expect(fetchUnsubscribe(TOKEN)).resolves.toEqual(PLACE)
    expect(mockedGet).toHaveBeenCalledWith('/unsubscribe', { params: { token: TOKEN } })
    mockedGet.mockRejectedValueOnce({ response: { status: 400, data: { detail: INVALID_LINK } } })
    await expect(fetchUnsubscribe('bad')).resolves.toBeNull()
    mockedGet.mockRejectedValueOnce({ response: { status: 500 } })
    await expect(fetchUnsubscribe(TOKEN)).rejects.toBeTruthy()
  })

  it('stops with a POST that carries the token in the body, not the address', async () => {
    mockedPost.mockResolvedValueOnce({ data: { ...PLACE, stopped: true }, status: 200, statusText: 'OK' })
    await expect(confirmUnsubscribe(TOKEN)).resolves.toMatchObject({ stopped: true })
    expect(mockedPost).toHaveBeenCalledWith('/unsubscribe', { token: TOKEN })
    mockedPost.mockRejectedValueOnce({ response: { status: 400 } })
    await expect(confirmUnsubscribe('bad')).resolves.toBeNull()
  })

  it('sends GA only a coded content type', () => {
    expect(unsubscribeContentType('place')).toBe('weekly_email')
    expect(unsubscribeContentType('topic')).toBe('topic_alert')
    expect(unsubscribeContentType('all')).toBe('all_email')
  })
})
