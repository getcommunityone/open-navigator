// What each agenda or minutes button says (#5714).
import type { OfficialDocument } from '../api/meetingDocuments'
import { formatDate } from '../pages/meetingDocumentsSummary'

interface DocumentKind {
  name: string
  /** For the meeting's own file. */
  read: string
  /** For a file of the same place and day that may be another meeting's. */
  readOther: string
}

const KINDS: Record<string, DocumentKind> = {
  agenda: { name: 'Agenda', read: 'Read the agenda', readOther: 'Read an agenda from that day' },
  minutes: { name: 'Minutes', read: 'Read the minutes', readOther: 'Read minutes from that day' },
  packet: { name: 'Agenda packet', read: 'Read the agenda packet', readOther: 'Read an agenda packet from that day' },
}

export function documentKind(type: string): DocumentKind {
  return KINDS[type] ?? { name: 'Document', read: 'Read the document', readOther: 'Read a document from that day' }
}

// Words a title can hold that say nothing the button and the page don't already say.
const FILLER =
  /\b(agenda|agendas|minutes|packet|meeting|meetings|document|file|pdf|docx?|the|of|for|and|on|at|am|pm|january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\b/g

/** True when the title names more than the kind of file and its date ("Special Meeting Agenda" does, "agenda.pdf" doesn't). */
export function titleAddsSomething(title: string): boolean {
  const rest = title
    .toLowerCase()
    .replace(/\.(pdf|docx?|html?)$/, '')
    .replace(/\d+(st|nd|rd|th)\b/g, ' ')
    .replace(/[^a-z]+/g, ' ')
    .replace(FILLER, ' ')
  return rest.split(' ').some((word) => word.length > 1)
}

export interface DocumentButton {
  doc: OfficialDocument
  /** What the button says. */
  label: string
  /** The line under it, when it tells the reader something more. */
  detail: string | null
}

const titleOf = (doc: OfficialDocument) => doc.document_title?.trim() || null

/**
 * One button per file, in the order given. A lone agenda is "Read the agenda". When there are two of a kind each is named
 * by its title, and by its number when the titles can't tell them apart. `tied` is false for the day's other files, which
 * are never called "the" agenda.
 */
export function documentButtons(docs: OfficialDocument[], tied = true): DocumentButton[] {
  return docs.map((doc) => {
    const same = docs.filter((other) => other.document_type === doc.document_type)
    const kind = documentKind(doc.document_type)
    const read = tied ? kind.read : kind.readOther
    const title = titleOf(doc)
    const useful = title && titleAddsSomething(title) ? title : null
    if (same.length === 1) return { doc, label: read, detail: useful }
    const own = title && same.filter((other) => titleOf(other)?.toLowerCase() === title.toLowerCase()).length === 1
    if (own) {
      const saysKind = title.toLowerCase().includes(kind.name.toLowerCase())
      return { doc, label: title, detail: saysKind ? null : kind.name }
    }
    return { doc, label: `${read}, file ${same.indexOf(doc) + 1} of ${same.length}`, detail: useful }
  })
}

/** True for a copy archive.org saved, which is not the original (#5880). */
export function isSavedCopy(url: string): boolean {
  return /^https?:\/\/web\.archive\.org\//i.test(url)
}

/** What a button says when its file doesn't open on our page. */
export function opensElsewhere(url: string): string {
  return isSavedCopy(url) ? 'Opens the copy archive.org saved, in a new tab' : 'Opens the original in a new tab'
}

export const SHOWN_AT_FIRST = 4

/** The buttons shown at first and the ones behind "Show more". Every kind of file held gets one of the first places. */
export function firstAndRest(buttons: DocumentButton[], limit = SHOWN_AT_FIRST): { first: DocumentButton[]; rest: DocumentButton[] } {
  const firstOfKind = buttons.filter((b, i) => buttons.findIndex((o) => o.doc.document_type === b.doc.document_type) === i)
  const picked = new Set([...firstOfKind, ...buttons.filter((b) => !firstOfKind.includes(b))].slice(0, limit))
  return { first: buttons.filter((b) => picked.has(b)), rest: buttons.filter((b) => !picked.has(b)) }
}

/** What the viewer is given for a file: its kind, with the day and where it was published when we hold them. */
export function documentTarget(doc: OfficialDocument, tied = true): { url: string; label: string; caption?: string } {
  const caption = [tied ? null : 'Not tied to this meeting', doc.meeting_date ? formatDate(doc.meeting_date) : null, doc.source_label].filter(Boolean).join(' · ')
  return { url: doc.document_url, label: documentKind(doc.document_type).name, caption: caption || undefined }
}
