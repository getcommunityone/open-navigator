import { describe, expect, it } from 'vitest'
import { documentNoun, downloadName, looksLikePdf, pagesInView, stepZoom, ZOOM_STEPS } from './documentViewer'

describe('what a file is', () => {
  it('knows a PDF by its first bytes', () => {
    expect(looksLikePdf(new TextEncoder().encode('%PDF-1.7'))).toBe(true)
    expect(looksLikePdf(new TextEncoder().encode('<!doctype html>'))).toBe(false)
    expect(looksLikePdf(new Uint8Array())).toBe(false)
  })

  it('names what isn’t one', () => {
    expect(documentNoun('text/html; charset=utf-8')).toBe('web page')
    expect(documentNoun('application/vnd.openxmlformats-officedocument.wordprocessingml.document')).toBe('Word document')
    expect(documentNoun('application/octet-stream')).toBe('file')
  })
})

describe('which pages to draw', () => {
  const heights = Array.from({ length: 500 }, () => 1000)

  it('draws only the pages near the screen, of 500', () => {
    expect(pagesInView(heights, 0, 800, 0)).toEqual({ first: 1, last: 2, current: 1 })
    expect(pagesInView(heights, 250_000, 800, 0)).toEqual({ first: 250, last: 252, current: 251 })
  })

  it('reads the page that fills most of the screen, and the last one at the end', () => {
    expect(pagesInView([1000, 1000, 1000], 700, 800, 0).current).toBe(2)
    expect(pagesInView([1000, 1000, 200], 1400, 800, 0).current).toBe(3)
    expect(pagesInView([300, 300], 0, 800, 0).current).toBe(1)
  })

  it('counts the space between pages', () => {
    expect(pagesInView([100, 100, 100, 100], 224, 100, 12).current).toBe(3)
  })

  it('has a first page before anything is measured', () => {
    expect(pagesInView([], 0, 800)).toEqual({ first: 1, last: 1, current: 1 })
  })
})

describe('zoom and download', () => {
  it('steps in and out and stops at the ends', () => {
    expect(stepZoom(1, 1)).toBe(1.25)
    expect(stepZoom(1, -1)).toBe(0.75)
    expect(stepZoom(ZOOM_STEPS[0], -1)).toBe(ZOOM_STEPS[0])
    expect(stepZoom(ZOOM_STEPS[ZOOM_STEPS.length - 1], 1)).toBe(ZOOM_STEPS[ZOOM_STEPS.length - 1])
  })

  it('names the downloaded file', () => {
    expect(downloadName('Agenda', 'December 7, 2026')).toBe('agenda-december-7-2026.pdf')
    expect(downloadName('')).toBe('document.pdf')
  })
})
