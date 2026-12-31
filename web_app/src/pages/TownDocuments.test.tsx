// A town's agendas and minutes on its Meetings page (#5714). Places and files here are test fixtures, not records.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { PlaceMeetingDocuments } from '../api/meetingDocuments'
import TownDocuments, { groupByYear } from './MeetingDocuments'

vi.mock('../components/DocumentViewer', () => ({ default: () => null }))

const PLACE = 'testville_0100001'
const meeting = (day: number, body: string | null = 'City Council'): PlaceMeetingDocuments => ({
  doc_date: `2026-12-${String(day).padStart(2, '0')}`,
  body_name: body,
  event_meeting_id: null,
  documents: [
    { document_type: 'agenda', document_url: `https://example.gov/${day}/agenda`, source: 'example' },
    { document_type: 'minutes', document_url: `https://example.gov/${day}/minutes`, source: 'example' },
  ],
})

/** `total` is the place's whole count of meetings with a file, which the API gives even when `limit` cuts the list. */
function draw(meetings?: PlaceMeetingDocuments[], total = meetings?.length ?? 0) {
  const qc = new QueryClient()
  if (meetings) {
    qc.setQueryData(['meeting-documents', PLACE, 'newest', 6], {
      jurisdiction_id: PLACE,
      meeting_count: total,
      document_count: total * 2,
      meetings,
    })
  }
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <TownDocuments jurisdictionId={PLACE} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return { html, qc }
}
const count = (html: string, part: string) => html.split(part).length - 1

describe('the town’s agendas and minutes', () => {
  it('shows the six newest meetings as open rows with their buttons', () => {
    const { html } = draw([9, 8, 7, 6, 5, 4, 3].map((d) => meeting(d)))
    expect(html).toContain('id="documents"')
    expect(count(html, 'data-testid="document-row"')).toBe(6)
    expect(count(html, 'aria-label="Agenda, City Council • December')).toBe(6)
    expect(count(html, 'aria-label="Minutes, City Council • December')).toBe(6)
    expect(html).not.toContain('December 3, 2026')
  })

  it('offers all of them by year, folded, and asks for them only when opened', () => {
    const { html, qc } = draw([9, 8, 7, 6, 5, 4].map((d) => meeting(d)), 40)
    expect(html).toContain('80 agendas or minutes on file')
    expect(html).toContain('All agendas and minutes, by year')
    expect(html).not.toMatch(/<details[^>]* open/)
    expect(html).not.toContain('data-testid="document-years"')
    expect(qc.getQueryState(['meeting-documents', PLACE])?.fetchStatus ?? 'idle').toBe('idle')
  })

  it('doesn’t repeat a place’s few files in a list by year', () => {
    expect(draw([meeting(9), meeting(8)]).html).not.toContain('by year')
  })

  it('says the date and that the board is not named, never just "Meeting"', () => {
    const { html } = draw([meeting(9, null)])
    expect(html).toContain('>December 9, 2026</p>')
    expect(html).toContain('>Board not named</p>')
    expect(html).not.toContain('>Meeting<')
  })

  it('opens a Word file or web page where it is, and says when a file is archive.org’s copy', () => {
    const label = 'The government’s own website, saved by archive.org'
    const saved = 'https://web.archive.org/web/20260201000000'
    const { html } = draw([
      {
        ...meeting(9),
        documents: [
          { document_type: 'agenda', document_url: `${saved}if_/https://example.gov/a.pdf`, source: 'web_archive', source_label: label, opens_here: true },
          { document_type: 'minutes', document_url: `${saved}/https://example.gov/m.doc`, source: 'web_archive', source_label: label, opens_here: false },
        ],
      },
    ])
    expect(html).toContain(`>${label}</p>`)
    expect(html).toContain(`href="${saved}/https://example.gov/m.doc" target="_blank"`)
    expect(html).toContain('Opens the copy archive.org saved, in a new tab')
    expect(count(html, '<button')).toBe(1)
    // A file from anywhere else says nothing new.
    expect(draw([meeting(9)]).html).not.toContain('archive.org')
  })

  it('says when there are none, and holds its place while loading', () => {
    expect(draw([]).html).toContain('No agendas or minutes on file for this place yet.')
    const loading = draw().html
    expect(loading).toContain('id="documents"')
    expect(loading).not.toContain('No agendas or minutes on file')
  })

  it('groups meetings by year in the order given', () => {
    const rows = [meeting(9), { ...meeting(8), doc_date: '2025-01-02' }, meeting(7)]
    expect(groupByYear(rows).map((y) => [y.year, y.meetings.length])).toEqual([['2026', 2], ['2025', 1]])
  })
})
