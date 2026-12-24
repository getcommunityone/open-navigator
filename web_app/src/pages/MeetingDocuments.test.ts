/**
 * Tests for MeetingDocuments (#3558)
 *
 * The meeting-documents page showed "0 meetings · 0 documents" for places that
 * have recorded meetings but no scraped agendas or minutes.  The API's
 * `meeting_count` only counts meetings with documents; using it with the label
 * "meetings" misleads residents.
 *
 * Fix: use `document_count` with the label "agendas or minutes on file".
 */
import { describe, expect, it } from 'vitest'
import { formatDate } from './MeetingDocuments'
import { agendaOrMinutesSummary } from './meetingDocumentsSummary'

describe('agendaOrMinutesSummary (#3558)', () => {
  it('says "0 agendas or minutes on file" for a place with recordings but no documents', () => {
    // Before the fix this path showed "0 meetings · 0 documents", misleading
    // residents who could see recordings in the weekly edition.
    expect(agendaOrMinutesSummary(0)).toBe('0 agendas or minutes on file')
  })

  it('uses singular for exactly 1 document', () => {
    expect(agendaOrMinutesSummary(1)).toBe('1 agenda or minutes on file')
  })

  it('uses plural for 2 or more documents', () => {
    expect(agendaOrMinutesSummary(2)).toBe('2 agendas or minutes on file')
    expect(agendaOrMinutesSummary(123)).toBe('123 agendas or minutes on file')
  })

  it('formats large counts with locale separators', () => {
    // toLocaleString inserts commas or dots depending on locale; just check the
    // number and label are both present in the output.
    const result = agendaOrMinutesSummary(1500)
    expect(result).toContain('agendas or minutes on file')
    expect(result).toMatch(/1[,.]?500/)
  })
})

describe('formatDate (#5243)', () => {
  it('shows the day in the record, never the day before', () => {
    const tz = process.env.TZ
    process.env.TZ = 'America/Chicago'
    try {
      expect(formatDate('2026-05-18')).toContain('18')
      expect(formatDate('2026-01-01')).toContain('2026')
    } finally {
      process.env.TZ = tz
    }
  })
  it('keeps text that is not a date', () => expect(formatDate('Undated')).toBe('Undated'))
})
