import type { ReactNode } from 'react'

/** Below xl the list of topics is hidden, so the topics, their places and their questions open from here (#5300). It names the topic on
 *  the map, so the reader knows what the shades are about before opening it (#5774). */
export default function SmallScreenTopics({ current, children }: { current?: string; children: ReactNode }) {
  return (
    <details className="min-w-0 flex-1 rounded-lg border border-slate-500 bg-white xl:hidden">
      <summary className="min-h-11 cursor-pointer px-3 py-2.5 text-[15px] font-semibold text-slate-900">{current ? <><span className="sr-only">Choose a topic. On the map: </span>{current}<span className="ml-2 font-normal text-teal-800 underline">Change</span></> : 'Choose a topic'}</summary>
      <div className="border-t border-slate-200">{children}</div>
    </details>
  )
}
