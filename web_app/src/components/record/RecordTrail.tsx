// The way back from a decision's or a meeting's page (#5569): Back, and on a wide screen the trail up to the town.
import { useLocation, useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import PageBreadcrumb, { type BreadcrumbItem } from '../PageBreadcrumb'

export default function RecordTrail({ items }: { items: readonly BreadcrumbItem[] }) {
  const navigate = useNavigate()
  const { key } = useLocation()
  // Back to wherever the reader came from (home, search, a card), or to search on a page opened from outside.
  const goBack = () => (key && key !== 'default' ? navigate(-1) : navigate('/search'))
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
