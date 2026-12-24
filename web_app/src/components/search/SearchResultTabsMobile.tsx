import { useEffect, useRef, type ReactNode } from 'react'
import { useScrollEdges } from '../../hooks/useScrollEdges'

export interface MobileResultTabItem {
  key: string
  label: string
  icon: ReactNode
  count?: string
}

/**
 * Horizontal result-type tabs shown below `lg` on `/search` (#5123, #5177). Uses compact spacing and the shared
 * scroll-edge fade (`useScrollEdges` + `index.css`, #4568) without opaque edge chevron blocks so the next category
 * visibly peeks into view on narrow phones.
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
  const strip = useRef<HTMLElement>(null)
  useScrollEdges(strip)
  const tabKeys = tabs.map((t) => t.key).join(',')

  useEffect(() => {
    const nav = strip.current
    if (!nav) return
    const open = nav.querySelector<HTMLElement>('[aria-current="page"]')
    if (open && nav.scrollWidth > nav.clientWidth) {
      nav.scrollLeft +=
        open.getBoundingClientRect().left - nav.getBoundingClientRect().left - (nav.clientWidth - open.offsetWidth) / 2
    }
  }, [activeKey, tabKeys])

  return (
    <div
      className="relative mb-3 flex items-center border-b border-gray-200 lg:hidden"
      data-testid="search-result-tabs"
    >
      <nav
        ref={strip}
        className="-mb-px flex min-w-0 flex-1 gap-x-3 overflow-x-auto pr-8 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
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
              className={`group inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap border-b-2 px-1 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'border-primary-600 text-primary-700'
                  : 'border-transparent text-gray-600 hover:border-gray-300 hover:text-gray-800'
              }`}
            >
              <span className={isActive ? 'text-primary-600' : 'text-gray-500 group-hover:text-gray-600'}>
                {icon}
              </span>
              {label}
              {count !== undefined && (
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-bold ${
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
