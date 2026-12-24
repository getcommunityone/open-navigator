import type { ReactNode } from 'react'

export interface MobileResultTabItem {
  key: string
  label: string
  icon: ReactNode
  count?: string
}

/**
 * Compact wrapped result-type tabs shown below `lg` on `/search` (#5123, #5177, #5189). Wraps cleanly onto short
 * rows so every category (Meetings, Bills, Organizations, etc.) is visible without blind sideways scrolling or
 * mid-word clipping on narrow phones.
 */
export default function SearchResultTabsMobile({
  tabs,
  activeKey,
  onSelect,
}: {
  tabs: MobileResultTabItem[]
  activeKey: string
  onSelect: (key: string) => void
}) {
  return (
    <div
      className="mb-3 border-b border-gray-200 pb-1.5 lg:hidden"
      data-testid="search-result-tabs"
    >
      <nav
        className="flex flex-wrap items-center gap-x-2.5 gap-y-1"
        aria-label="Result types"
      >
        {tabs.map(({ key, label, icon, count }) => {
          const isActive = activeKey === key
          return (
            <button
              key={key}
              type="button"
              onClick={() => onSelect(key)}
              aria-current={isActive ? 'page' : undefined}
              className={`group inline-flex items-center gap-1 whitespace-nowrap border-b-2 px-0.5 py-1 text-xs font-medium transition-colors sm:text-sm ${
                isActive
                  ? 'border-primary-600 font-semibold text-primary-700'
                  : 'border-transparent text-gray-600 hover:border-gray-300 hover:text-gray-800'
              }`}
            >
              <span className={`hidden sm:inline-flex ${isActive ? 'text-primary-600' : 'text-gray-500 group-hover:text-gray-600'}`}>
                {icon}
              </span>
              {label}
              {count !== undefined && (
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[11px] font-bold leading-none ${
                    isActive ? 'bg-primary-100 text-primary-700' : 'bg-gray-100 text-gray-600'
                  }`}
                >
                  {count}
                </span>
              )}
            </button>
          )
        })}
      </nav>
    </div>
  )
}
