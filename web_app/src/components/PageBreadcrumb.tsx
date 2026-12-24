import { Link } from 'react-router-dom'

export interface BreadcrumbItem {
  label: string
  /** Destination route; omit or pass null for the current page (or an unlinked ancestor). */
  to?: string | null
  /** Optional click handler when updating query params in place. */
  onClick?: () => void
}

/**
 * Shared inner-page breadcrumb (#5177): one uniform `Home › …` trail across Your Town, Stories, Search, and How it
 * works so the way up and back home looks and behaves the same everywhere. The separator is `›`, not
 * `/`, because the Stories section is named `Topics / Stories` to match the top nav (#5166).
 */
export default function PageBreadcrumb({
  items,
  testId,
  className = 'mb-3 text-sm text-stone-600',
}: {
  items: readonly BreadcrumbItem[]
  testId?: string
  className?: string
}) {
  if (items.length === 0) return null
  return (
    <nav aria-label="Breadcrumb" className={className} data-testid={testId}>
      <ol className="m-0 flex list-none flex-wrap items-center gap-x-2 gap-y-1 p-0">
        {items.map((item, i) => {
          const isLast = i === items.length - 1
          return (
            <li key={`${i}-${item.label}`} className="flex items-center gap-x-2">
              {i > 0 && (
                <span aria-hidden="true" className="text-stone-400">
                  ›
                </span>
              )}
              {item.to && !isLast ? (
                <Link
                  to={item.to}
                  onClick={item.onClick}
                  className="font-medium text-teal-800 underline underline-offset-2 hover:text-teal-950"
                >
                  {item.label}
                </Link>
              ) : item.onClick && !isLast ? (
                <button
                  type="button"
                  onClick={item.onClick}
                  className="font-medium text-teal-800 underline underline-offset-2 hover:text-teal-950"
                >
                  {item.label}
                </button>
              ) : (
                <span
                  aria-current={isLast ? 'page' : undefined}
                  className={isLast ? 'font-semibold text-stone-900' : 'text-stone-600'}
                >
                  {item.label}
                </span>
              )}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
