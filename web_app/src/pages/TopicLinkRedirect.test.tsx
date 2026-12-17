import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const nav = vi.hoisted(() => ({ to: null as string | null }))
vi.mock('react-router-dom', async (load) => ({
  ...(await load<typeof import('react-router-dom')>()),
  Navigate: ({ to }: { to: string }) => {
    nav.to = to
    return null
  },
}))
vi.mock('./NotFound', () => ({ default: () => <p>Page Not Found</p> }))

import TopicLinkRedirect from './TopicLinkRedirect'

async function open(answer: () => Promise<{ url: string }>): Promise<string> {
  nav.to = null
  const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
  await client.prefetchQuery({ queryKey: ['event-topic-link', 'abc'], queryFn: answer, retry: false }) // a failed lookup is kept, not retried
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/topics/abc']}>
        <Routes>
          <Route path="topics/:topicId" element={<TopicLinkRedirect />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('an old topic link (#4282)', () => {
  it('opens the page the API names', async () => {
    await open(async () => ({ url: '/decisions/abc' }))
    expect(nav.to).toBe('/decisions/abc')
  })
  it('shows Page Not Found for an unknown topic', async () => {
    const html = await open(() => Promise.reject({ response: { status: 404 } }))
    expect(html).toContain('Page Not Found')
    expect(nav.to).toBeNull()
  })
})
