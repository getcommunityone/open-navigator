import type { ReactNode } from 'react'

/** Below xl the metrics panel is hidden, so the meeting topics, their questions and the cameras open from here (#5300). */
export default function SmallScreenTopics({ children }: { children: ReactNode }) {
  return (
    <details className="w-full rounded-lg border border-slate-500 bg-white xl:hidden">
      <summary className="min-h-11 cursor-pointer px-3 py-2.5 text-[15px] font-semibold text-slate-900">Meeting topics and camera locations</summary>
      <div className="border-t border-slate-200">{children}</div>
    </details>
  )
}
