import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ChevronLeftIcon, ChevronRightIcon } from '@heroicons/react/24/outline'
import { scrollEdges, useScrollEdges } from '../../hooks/useScrollEdges'

export interface MobileResultTabItem {
  key: string
  label: string
  icon: ReactNode
  count?: string
}

/**
 * Horizontal result-type tabs shown below `lg` on `/search` (#5123). Matches the town tab strip's scroll-edge fade and
 * prev/next chevron controls (#4568) so off-screen categories are clearly scrollable instead of abruptly clipped.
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
  const [edges, setEdges] = useState({ left: false, right: false })
  const tabKeys = tabs.map((t) => t.key).join(',')

  useEffect(() => {
    const nav = strip.current
    if (!nav) return
    const update = () => {
      const next = scrollEdges(nav)
      setEdges((prev) => (prev.left === next.left && prev.right === next.right ? prev : next))
    }
    const open = nav.querySelector<HTMLElement>('[aria-current="page"]')
    if (open) {
      nav.scrollLeft +=
        open.getBoundingClientRect().left - nav.getBoundingClientRect().left - (nav.clientWidth - open.offsetWidth) / 2
    }
    update()
    nav.addEventListener('scroll', update, { passive: true })
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(update)
    if (ro) {
      ro.observe(nav)
      for (const child of Array.from(nav.children)) ro.observe(child)
    }
    return () => {
      nav.removeEventListener('scroll', update)
      ro?.disconnect()
    }
  }, [activeKey, tabKeys])

  const pageTabs = (dir: -1 | 1) => {
    const nav = strip.current
    if (!nav) return
    const step = Math.max(120, Math.floor(nav.clientWidth * 0.75)) * dir
    if (typeof nav.scrollBy === 'function') nav.scrollBy({ left: step, behavior: 'smooth' })
    else nav.scrollLeft += step
  }

  return (
    <div
      className="relative mb-6 flex items-center border-b border-gray-200 lg:hidden"
      data-testid="search-result-tabs"
    >
      {edges.left && (
        <button
          type="button"
          onClick={() => pageTabs(-1)}
          aria-label="Previous result types"
          data-testid="search-tabs-prev"
          className="z-10 flex h-11 w-9 shrink-0 items-center justify-center bg-[#fafaf9] text-gray-700 hover:text-gray-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#0f766e]"
        >
          <ChevronLeftIcon className="h-5 w-5" aria-hidden="true" />
        </button>
      )}
      <nav
        ref={strip}
        className="-mb-px flex min-w-0 flex-1 gap-x-6 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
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
              className={`group inline-flex shrink-0 items-center gap-2 whitespace-nowrap border-b-2 px-1 py-3 text-sm font-medium transition-colors ${
                isActive
                  ? 'border-primary-600 text-primary-700'
                  : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'
              }`}
            >
              <span className={isActive ? 'text-primary-600' : 'text-gray-500 group-hover:text-gray-500'}>
                {icon}
              </span>
              {label}
              {count !== undefined && (
                <span
                  className={`rounded-full px-2.5 py-1 text-sm font-bold ${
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
      {edges.right && (
        <button
          type="button"
          onClick={() => pageTabs(1)}
          aria-label="Next result types"
          data-testid="search-tabs-next"
          className="z-10 flex h-11 w-9 shrink-0 items-center justify-center bg-[#fafaf9] text-gray-700 hover:text-gray-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#0f766e]"
        >
          <ChevronRightIcon className="h-5 w-5" aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
