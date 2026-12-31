import { Fragment, type ReactNode } from 'react'

/**
 * Renders Open Publica's markdown summary as React elements: headings, bullet lists, paragraphs and **bold**.
 * No HTML is ever injected (no dangerouslySetInnerHTML); anything else stays plain text.
 */

function inline(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*)/g)
  return parts.map((p, i) =>
    p.startsWith('**') && p.endsWith('**') && p.length > 4 ? (
      <strong key={i}>{p.slice(2, -2)}</strong>
    ) : (
      <Fragment key={i}>{p.replace(/__|`/g, '')}</Fragment>
    ),
  )
}

const NOBODY_SPOKE = /^(?:there (?:was|were) )?no (?:one|members? of the public|public|written|other|in-person|speakers?|comments?|residents?)\b/i

/** In the public comment section, what people said comes before the line that says nobody spoke on the other items (#5821). */
export function spokenFirst(heading: string, items: string[]): string[] {
  if (!/public comment/i.test(heading)) return items
  const silent = (li: string) => NOBODY_SPOKE.test(li.replace(/\*\*/g, ''))
  return [...items.filter((li) => !silent(li)), ...items.filter(silent)]
}

export default function OpenPublicaSummary({ markdown, skipTitle = true }: { markdown: string; skipTitle?: boolean }) {
  const blocks: ReactNode[] = []
  let list: string[] = []
  let firstHeading = true
  let section = ''

  const flush = () => {
    if (list.length) {
      blocks.push(
        <ul key={`ul-${blocks.length}`} className="my-2 list-disc space-y-1 pl-5">
          {spokenFirst(section, list).map((li, i) => (
            <li key={i}>{inline(li)}</li>
          ))}
        </ul>,
      )
      list = []
    }
  }

  for (const raw of markdown.split('\n')) {
    const line = raw.trim()
    if (!line) {
      flush()
      continue
    }
    const h = /^(#{1,6})\s+(.*)$/.exec(line)
    if (h) {
      flush()
      section = h[2]
      // The first "# Title" repeats the meeting title shown above it.
      if (skipTitle && firstHeading && h[1].length === 1) {
        firstHeading = false
        continue
      }
      firstHeading = false
      blocks.push(
        <h3 key={`h-${blocks.length}`} className="mt-4 text-base font-semibold text-gray-900">
          {inline(h[2])}
        </h3>,
      )
      continue
    }
    const li = /^(?:[-*+]|\d+\.)\s+(.*)$/.exec(line)
    if (li) {
      list.push(li[1])
      continue
    }
    flush()
    blocks.push(
      <p key={`p-${blocks.length}`} className="my-2">
        {inline(line)}
      </p>,
    )
  }
  flush()
  return <div className="text-sm leading-relaxed text-gray-700">{blocks}</div>
}
