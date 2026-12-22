import type { ReactNode } from 'react'

/**
 * The home topic map's menu row: the Question menu and the Compare menu (#3195).
 *
 * #3351 (owner, 12 Dec 2026: "The question does not fit on the screen"): a native select can't wrap, so the question keeps at
 * least 22rem (or the whole row when the row is narrower). When both menus don't fit on one line, the Compare menu moves to
 * the next line instead of squeezing the question to a letter. The question still ends in "…" below 22rem, with the whole
 * question in the list and the tooltip (#2133).
 *
 * #3521: on a phone the question always takes its own row (sharing one squeezed it to nothing); from md up it shares the row
 * with Compare when both fit.
 */
export default function ReadsMenus({ question, layer, when }: { question: ReactNode; layer: ReactNode; when?: ReactNode }) {
  if (!question && !layer && !when) return null
  return (
    <div className={`flex min-w-0 flex-wrap items-center justify-start gap-x-4 gap-y-1 md:justify-end${question ? ' w-full' : ''}`} data-testid="reads-menus">
      {question ? (
        <div className="flex min-w-[min(100%,22rem)] flex-1 basis-full justify-start md:basis-auto" data-question-wrap="" data-reads-question="">
          {question}
        </div>
      ) : null}
      {when ? <div className="shrink-0">{when}</div> : null}
      {layer ? <div className="shrink-0">{layer}</div> : null}
    </div>
  )
}
