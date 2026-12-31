// What the agenda and minutes buttons say (#5714). Files here are test fixtures, not records.
import { describe, expect, it } from 'vitest'
import type { OfficialDocument } from '../api/meetingDocuments'
import { documentButtons, documentTarget, firstAndRest, opensElsewhere, titleAddsSomething } from './officialDocuments'

const doc = (over: Partial<OfficialDocument> = {}): OfficialDocument => ({
  document_type: 'agenda',
  document_url: `https://example.gov/${Math.random()}`,
  document_title: null,
  meeting_date: '2026-12-07',
  match_basis: 'same_board',
  source_label: null,
  opens_here: true,
  ...over,
})
const labels = (docs: OfficialDocument[]) => documentButtons(docs).map((b) => [b.label, b.detail])

describe('titles', () => {
  it.each(['Agenda', 'agenda.pdf', 'Minutes 12/7/2026', 'Meeting Agenda', 'Agenda Packet for Monday, December 7th, 2026 at 6 PM'])(
    'says nothing new: %s',
    (title) => expect(titleAddsSomething(title)).toBe(false),
  )
  it.each(['Special Meeting Agenda', 'City Council Minutes', 'Amended agenda', 'Work session_agenda.pdf'])('adds something: %s', (title) =>
    expect(titleAddsSomething(title)).toBe(true),
  )
})

describe('button words', () => {
  it('names a lone file by its kind, with its title under it only when that adds something', () => {
    expect(
      labels([
        doc({ document_title: 'agenda.pdf' }),
        doc({ document_type: 'minutes', document_title: 'City Council Minutes' }),
        doc({ document_type: 'packet' }),
      ]),
    ).toEqual([
      ['Read the agenda', null],
      ['Read the minutes', 'City Council Minutes'],
      ['Read the agenda packet', null],
    ])
  })

  it('names two of a kind by their titles', () => {
    expect(labels([doc({ document_title: 'Regular agenda' }), doc({ document_title: 'Item 4 exhibit' })])).toEqual([
      ['Regular agenda', null],
      ['Item 4 exhibit', 'Agenda'],
    ])
  })

  it('numbers two of a kind that their titles cannot tell apart', () => {
    expect(labels([doc({ document_title: 'Agenda' }), doc({ document_title: 'agenda' }), doc()])).toEqual([
      ['Read the agenda, file 1 of 3', null],
      ['Read the agenda, file 2 of 3', null],
      ['Read the agenda, file 3 of 3', null],
    ])
  })

  it('shows four at first, one of every kind among them, in the order given', () => {
    const docs = [1, 2, 3, 4, 5].map((n) => doc({ document_title: `Board ${n} agenda` }))
    docs.push(doc({ document_type: 'minutes' }))
    const { first, rest } = firstAndRest(documentButtons(docs))
    expect(first.map((b) => b.label)).toEqual(['Board 1 agenda', 'Board 2 agenda', 'Board 3 agenda', 'Read the minutes'])
    expect(rest.map((b) => b.label)).toEqual(['Board 4 agenda', 'Board 5 agenda'])
    expect(firstAndRest(documentButtons(docs.slice(0, 4))).rest).toEqual([])
  })

  it('gives the viewer the kind, the day and where it was published', () => {
    expect(documentTarget(doc({ document_url: 'https://example.gov/a.pdf', source_label: 'Town website' }))).toEqual({
      url: 'https://example.gov/a.pdf',
      label: 'Agenda',
      caption: 'December 7, 2026 · Town website',
    })
    expect(documentTarget(doc({ document_type: 'packet', meeting_date: null })).caption).toBeUndefined()
  })

  it('never calls a file of another meeting that day "the" agenda, on its button or once it is open', () => {
    const others = [doc(), doc({ document_type: 'minutes' }), doc({ document_type: 'packet' })]
    expect(documentButtons(others, false).map((b) => b.label)).toEqual([
      'Read an agenda from that day',
      'Read minutes from that day',
      'Read an agenda packet from that day',
    ])
    expect(documentButtons([doc(), doc()], false)[0].label).toBe('Read an agenda from that day, file 1 of 2')
    expect(documentTarget(doc(), false).caption).toBe('Not tied to this meeting · December 7, 2026')
  })
})

describe('a file that does not open on our page', () => {
  it('says whose copy it is (#5880)', () => {
    expect(opensElsewhere('https://example.gov/agenda.docx')).toBe('Opens the original in a new tab')
    expect(opensElsewhere('https://web.archive.org/web/20260101000000/https://example.gov/agenda.docx')).toBe('Opens the copy archive.org saved, in a new tab')
  })
})
