// The sections a town page keeps behind More (#5765): a short strip reads at a glance, and every section keeps its own page.
import { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { ChevronDownIcon } from '@heroicons/react/24/outline'
import type { TownTab } from '../../utils/townPaths'

export default function TownMoreTabs({ tabs }: { tabs: readonly TownTab[] }) {
  const { pathname } = useLocation()
  // Open for one address only, so choosing a section closes the list.
  const [openAt, setOpenAt] = useState<string | null>(null)
  const open = openAt === pathname
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    const outside = (e: PointerEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpenAt(null)
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [open])
  if (tabs.length === 0) return null
  const here = tabs.find((t) => t.to === pathname.replace(/\/+$/, ''))
  return (
    <div
      ref={box}
      className="relative shrink-0"
      data-testid="town-more"
      onBlur={(e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget as Node)) setOpenAt(null)
      }}
      onKeyDown={(e) => {
        if (e.key !== 'Escape' || !open) return
        e.preventDefault()
        setOpenAt(null)
        button.current?.focus()
      }}
    >
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls="town-more-list"
        onClick={() => setOpenAt(open ? null : pathname)}
        className={`flex min-h-[44px] items-center gap-1 whitespace-nowrap border-0 bg-transparent px-3 py-3 text-[15px] font-semibold ${here ? 'text-gray-900 shadow-[inset_0_-3px_0_#0f766e]' : 'text-gray-600 hover:text-gray-900'}`}
      >
        {here ? <><span className="sr-only">More, open: </span>{here.label}</> : 'More'}
        <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
      </button>
      <ul id="town-more-list" hidden={!open} className="absolute right-0 top-full z-30 m-0 mt-1 min-w-[200px] list-none rounded-lg border border-gray-200 bg-white p-1 shadow-lg">
        {tabs.map((t) => (
          <li key={t.key}>
            <NavLink to={t.to} end={t.end} className={({ isActive }) => `flex min-h-[44px] items-center rounded-md px-3 text-[15px] font-semibold hover:bg-gray-100 ${isActive ? 'text-teal-800' : 'text-gray-800'}`}>
              {t.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </div>
  )
}
