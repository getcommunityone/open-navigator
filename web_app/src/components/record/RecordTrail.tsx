// The way back from a decision's or a meeting's page (#5569): Back, and on a wide screen the trail up to the town.
import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { historyIndex } from '../../lib/pageClose'
import PageBreadcrumb, { type BreadcrumbItem } from '../PageBreadcrumb'

/** Where Back goes: the entry before this one when it is ours, else search (a page opened from outside). */
// eslint-disable-next-line react-refresh/only-export-components
export function backTo(index: number): -1 | '/search' {
  return index > 0 ? -1 : '/search'
}

export default function RecordTrail({ items }: { items: readonly BreadcrumbItem[] }) {
  const navigate = useNavigate()
  const goBack = () => {
    const to = backTo(historyIndex())
    if (to === -1) navigate(-1)
    else navigate(to)
  }
  return (
    <div className="mb-1 flex flex-wrap items-center gap-x-6 sm:mb-3">
      <button type="button" onClick={goBack} className="inline-flex min-h-[44px] items-center gap-1.5 pr-2 text-base font-semibold text-teal-800 hover:text-teal-950">
        <ArrowLeft size={18} aria-hidden="true" />
        Back
      </button>
      <PageBreadcrumb items={items} testId="record-trail" className="hidden min-w-0 text-sm text-stone-700 sm:block" />
    </div>
  )
}
