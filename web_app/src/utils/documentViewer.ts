// The document viewer's plain rules (#5714): what a file is, which pages to draw, and how far to zoom.

/** A word for a file that isn't a PDF, from what the server said it is. */
export function documentNoun(contentType: string): string {
  const ct = contentType.toLowerCase()
  if (ct.includes('html')) return 'web page'
  if (ct.includes('msword') || ct.includes('wordprocessing')) return 'Word document'
  if (ct.includes('spreadsheet') || ct.includes('ms-excel')) return 'spreadsheet'
  if (ct.includes('presentation') || ct.includes('powerpoint')) return 'slideshow'
  if (ct.includes('rtf')) return 'rich text document'
  if (ct.includes('plain')) return 'text file'
  return 'file'
}

/** The first bytes of a PDF are always "%PDF". */
export function looksLikePdf(bytes: Uint8Array): boolean {
  return bytes[0] === 0x25 && bytes[1] === 0x50 && bytes[2] === 0x44 && bytes[3] === 0x46
}

/** A page's height over its width until it has been read: US letter. */
export const LETTER_RATIO = 11 / 8.5
/** The space between two pages, in pixels. */
export const PAGE_GAP = 12

export const ZOOM_STEPS = [0.75, 1, 1.25, 1.5, 2, 2.5, 3]

/** The next zoom step in or out; the end steps stay where they are. */
export function stepZoom(zoom: number, direction: 1 | -1): number {
  const next = direction === 1 ? ZOOM_STEPS.find((z) => z > zoom) : [...ZOOM_STEPS].reverse().find((z) => z < zoom)
  return next ?? zoom
}

export interface PagesInView {
  /** The first and last page to draw, counted from 1: the ones on screen and one screen either side. */
  first: number
  last: number
  /** The page being read: the one that fills the most of the screen. */
  current: number
}

/** Which pages of a long scroll to draw, so a packet of 500 pages only ever draws a few. */
export function pagesInView(heights: number[], scrollTop: number, viewHeight: number, gap = PAGE_GAP): PagesInView {
  let first = 0
  let last = 0
  let current = 1
  let most = 0
  let top = 0
  for (let i = 0; i < heights.length; i++) {
    const bottom = top + heights[i]
    if (bottom >= scrollTop - viewHeight && top <= scrollTop + 2 * viewHeight) {
      if (!first) first = i + 1
      last = i + 1
    }
    const seen = Math.min(bottom, scrollTop + viewHeight) - Math.max(top, scrollTop)
    if (seen > most) {
      most = seen
      current = i + 1
    }
    top = bottom + gap
  }
  // At the very end the last page is the one being read, even when the page before it fills more of the screen.
  if (scrollTop > 0 && heights.length && scrollTop + viewHeight >= top - gap - 1) current = heights.length
  return { first: first || 1, last: last || 1, current }
}

/** The name a downloaded file gets: "agenda-december-7-2026.pdf". */
export function downloadName(label: string, caption?: string): string {
  const slug = [label, caption]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 80)
  return `${slug || 'document'}.pdf`
}
