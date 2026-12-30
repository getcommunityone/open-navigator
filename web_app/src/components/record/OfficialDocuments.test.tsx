// A meeting's agenda and minutes (#5714). Places and files here are test fixtures, not records.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { OfficialDocument, OfficialDocumentsResponse } from '../../api/meetingDocuments'
import { DocumentViewerProvider } from '../DocumentViewerContext'
import OfficialDocuments, { OfficialDocumentsView } from './OfficialDocuments'

const doc = (over: Partial<OfficialDocument> = {}): OfficialDocument => ({
  document_type: 'agenda',
  document_url: 'https://example.gov/agenda.pdf',
  document_title: null,
  meeting_date: '2026-12-07',
  match_basis: 'same_board',
  source_label: null,
  opens_here: true,
  ...over,
})
const minutes = doc({ document_type: 'minutes', document_url: 'https://example.gov/minutes.pdf' })
const files = (documents: OfficialDocument[], same_day: OfficialDocument[] = []): OfficialDocumentsResponse => ({
  video_id: 'abcdefghijk',
  documents,
  same_day,
})

const view = (props: Partial<Parameters<typeof OfficialDocumentsView>[0]>) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <DocumentViewerProvider>
        <OfficialDocumentsView failed={false} onRetry={() => {}} townName="Testville" townId="testville_01" {...props} />
      </DocumentViewerProvider>
    </MemoryRouter>,
  )
const count = (html: string, part: string) => html.split(part).length - 1
const NONE = 'We don’t have an agenda or minutes for this meeting.'

describe('OfficialDocuments', () => {
  it('holds its place while loading, and says nothing about what we hold', () => {
    const html = view({})
    expect(html).toContain('Agenda and minutes')
    expect(html).toContain('data-testid="official-documents-loading"')
    expect(html).not.toContain(NONE)
  })

  it('says it could not load, with a Try again button', () => {
    const html = view({ failed: true })
    expect(html).toContain('We couldn’t load the agenda and minutes.')
    expect(html).toContain('Try again')
    expect(html).not.toContain(NONE)
  })

  it('gives each of the meeting’s files one button, at least 44 px high, that opens it here', () => {
    const html = view({ data: files([doc({ document_title: 'Special Meeting Agenda' }), minutes]) })
    expect(html).toContain('Read the agenda')
    expect(html).toContain('Special Meeting Agenda')
    expect(html).toContain('Read the minutes')
    expect(count(html, '<button type="button"')).toBe(2)
    expect(count(html, 'min-h-[44px]')).toBe(2)
    expect(html).not.toContain('example.gov')
    expect(html).not.toContain('data-testid="same-day-documents"')
    expect(html).not.toContain('Show more')
  })

  it('links to the original, and says so, for a file we cannot open here', () => {
    const html = view({ data: files([doc({ opens_here: false })]) })
    expect(html).toContain('href="https://example.gov/agenda.pdf" target="_blank" rel="noopener noreferrer"')
    expect(html).toContain('Opens the original in a new tab')
  })

  it('puts more than four files behind Show more', () => {
    const docs = [1, 2, 3, 4, 5, 6].map((n) => doc({ document_url: `https://example.gov/${n}`, document_title: `Board ${n} agenda` }))
    const html = view({ data: files(docs) })
    expect(count(html, 'data-testid="official-document"')).toBe(4)
    expect(html).toContain('Show more')
    expect(html).not.toContain('Board 5 agenda')
  })

  it('keeps other files of the day apart, folded, and says we can’t tie them to the meeting', () => {
    const html = view({ data: files([], [doc()]) })
    expect(html).toContain('We don’t have an agenda or minutes we can tie to this meeting.')
    expect(html).toContain('Other files from Testville that day')
    expect(html).toContain('We can’t tell which meeting these files belong to.')
    expect(html).toContain('<details class="mt-2" data-testid="same-day-documents">')
    expect(html).toContain('Read an agenda from that day')
    expect(html).not.toContain('Read the agenda')
    expect(html).toContain('All agendas and minutes for Testville')
  })

  it('says in one line that it has none, and links to the town’s agendas and minutes', () => {
    const html = view({ data: files([]) })
    expect(html).toContain(NONE)
    expect(html).toContain('href="/jurisdiction/testville_01/meetings#documents"')
    expect(html).toContain('All agendas and minutes for Testville')
    expect(view({ data: files([]), townId: null })).not.toContain('All agendas and minutes')
  })

  it('brings its own viewer to a page that has none, and reads the recording’s key', () => {
    const qc = new QueryClient()
    qc.setQueryData(['official-documents', 'openpublica:abc'], files([minutes]))
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <OfficialDocuments videoId="openpublica:abc" townName="Testville" townId="testville_01" />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    // A button, not a link: there is a viewer to open it in.
    expect(html).toMatch(/<button type="button"[^>]*data-testid="official-document"/)
    expect(html).toContain('Read the minutes')
  })
})
