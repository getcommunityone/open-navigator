import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ChevronLeftIcon, ChevronRightIcon } from '@heroicons/react/24/outline'
import { scrollEdges, useScrollEdges } from '../../hooks/useScrollEdges'

export interface KindTab {
  key: string
  label: string
  icon?: ReactNode
  count?: string
}

/**
 * The kinds of result, as one row of chips with their counts (#5123; at every width since #5568, where All comes first).
 * Matches the town tab strip's scroll-edge fade and prev/next chevron controls (#4568) so kinds off the edge are clearly
 * scrollable instead of abruptly clipped.
 */
export default function SearchKindTabs({
  tabs,
  activeKey,
  onSelect,
}: {
  tabs: KindTab[]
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
      className="relative mb-5 flex items-center"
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
        className="flex min-w-0 flex-1 gap-x-2 overflow-x-auto py-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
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
              className={`inline-flex min-h-[44px] shrink-0 items-center gap-2 whitespace-nowrap rounded-full border px-4 text-sm font-semibold transition-colors ${
                isActive ? 'border-teal-700 bg-teal-700 text-white' : 'border-stone-300 bg-white text-gray-800 hover:border-teal-700'
              }`}
            >
              {icon}
              {label}
              {count !== undefined && <span className={isActive ? 'font-normal text-white' : 'font-normal text-gray-600'}>{count}</span>}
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
