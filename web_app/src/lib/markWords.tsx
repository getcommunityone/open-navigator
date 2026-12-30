import type { ReactNode } from 'react'

const SKIP = new Set(['a', 'an', 'and', 'at', 'by', 'for', 'in', 'of', 'on', 'or', 'the', 'to'])

/** The typed words worth marking, longest first, without a plural s ("Data centers" → center, data). */
function wordsOf(query: string): string[] {
  const words = (query.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []).filter((w) => w.length > 1 && !SKIP.has(w))
  return [...new Set(words.map((w) => (w.length > 3 && w.endsWith('s') && !w.endsWith('ss') ? w.slice(0, -1) : w)))].sort((a, b) => b.length - a.length)
}

/** Whether the text holds any of the typed words. */
export function holdsWords(text: string, query: string): boolean {
  return wordsOf(query).some((w) => new RegExp(`(?<![\\p{L}\\p{N}])${w}`, 'iu').test(text))
}

/**
 * The text with the typed words marked (#5568), for a result whose match is in its own name or place, where the API sends
 * no marked passage. Every part is plain text to React.
 */
export function markWords(text: string, query: string): ReactNode {
  const words = wordsOf(query)
  if (words.length === 0) return text
  const parts = text.split(new RegExp(`((?<![\\p{L}\\p{N}])(?:${words.join('|')})[\\p{L}\\p{N}]*)`, 'giu'))
  return parts.map((part, i) =>
    i % 2 === 1 ? (
      <mark key={i} className="rounded bg-yellow-200 px-0.5 text-gray-900">
        {part}
      </mark>
    ) : (
      part
    ),
  )
}
