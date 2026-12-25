import type { ReactNode } from 'react'

/** Below xl the metrics panel is hidden, so the meeting topics, their questions and the cameras open from here (#5300). */
export default function SmallScreenTopics({ children }: { children: ReactNode }) {
  return (
    <details className="w-full rounded-lg border border-slate-200 bg-white p-2 xl:hidden">
      <summary className="cursor-pointer text-sm font-medium text-slate-800">Meeting topics and camera locations</summary>
      <div className="mt-2 flex flex-col gap-2">{children}</div>
    </details>
  )
}
