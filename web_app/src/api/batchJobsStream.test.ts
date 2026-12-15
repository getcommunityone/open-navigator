import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { openBatchJobsStream, parseSseBuffer } from './batchJobs'

// #3539: GET /api/batch-jobs/stream is admin-only, so the admin page reads it with fetch and the bearer token.
describe('parseSseBuffer (#3539)', () => {
  it('splits complete events and keeps the unfinished tail', () => {
    const { events, rest } = parseSseBuffer('event: summary\ndata: {"a":1}\n\n: keep-alive\n\nevent: summary\ndata: {"b"')
    expect(events).toEqual([{ event: 'summary', data: '{"a":1}' }])
    expect(rest).toBe('event: summary\ndata: {"b"')
  })
  it('joins multi-line data and defaults the event name', () => {
    const { events } = parseSseBuffer('data: one\ndata: two\n\n')
    expect(events).toEqual([{ event: 'message', data: 'one\ntwo' }])
  })
})

function streamOf(chunks: string[]): ReadableStream<Uint8Array> {
  const enc = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const c of chunks) controller.enqueue(enc.encode(c))
      controller.close()
    },
  })
}

describe('openBatchJobsStream (#3539)', () => {
  let token: string | null = null
  beforeEach(() => {
    token = null
    vi.stubGlobal('localStorage', { getItem: (k: string) => (k === 'auth_token' ? token : null) })
  })
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('sends the stored bearer token and delivers summary events', async () => {
    token = 'test-token'
    const fetchMock = vi.fn(async () => new Response(streamOf(['event: summary\ndata: {"tot', 'als":{}}\n\n'])))
    vi.stubGlobal('fetch', fetchMock)
    const onSummary = vi.fn()
    const onOpen = vi.fn()
    const onError = vi.fn()
    openBatchJobsStream('priority', { onOpen, onSummary, onError })
    await vi.waitFor(() => expect(onError).toHaveBeenCalled())
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toContain('/batch-jobs/stream?cohort=priority')
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer test-token')
    expect(onOpen).toHaveBeenCalledTimes(1)
    expect(onSummary).toHaveBeenCalledWith({ totals: {} })
  })

  it('reports an error, without opening, when the server refuses (403)', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{"detail":"Admin privileges required"}', { status: 403 })))
    const onOpen = vi.fn()
    const onError = vi.fn()
    openBatchJobsStream(undefined, { onOpen, onSummary: vi.fn(), onError })
    await vi.waitFor(() => expect(onError).toHaveBeenCalledTimes(1))
    expect(onOpen).not.toHaveBeenCalled()
  })

  it('stays quiet after stop', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, init: RequestInit) => {
        return await new Promise<Response>((_resolve, reject) => {
          init.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
        })
      }),
    )
    const onError = vi.fn()
    const stop = openBatchJobsStream(undefined, { onSummary: vi.fn(), onError })
    stop()
    await new Promise((r) => setTimeout(r, 10))
    expect(onError).not.toHaveBeenCalled()
  })
})
