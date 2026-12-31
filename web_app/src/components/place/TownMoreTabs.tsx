// The pages a short row of tabs keeps behind More: a town's other sections (#5765), and the other views of Maps (#5858).
import { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { ChevronDownIcon } from '@heroicons/react/24/outline'

export interface MoreTab {
  key: string
  label: string
  to: string
  end?: boolean
  /** In the row itself from 640 px, so listed here only on a phone (#5863). */
  phone?: boolean
}

export default function TownMoreTabs({ tabs, name = 'town-more' }: { tabs: readonly MoreTab[]; /** Its own on each page: the button points at the list by it. */ name?: string }) {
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
      className={`relative shrink-0 ${tabs.every((t) => t.phone) ? 'sm:hidden' : ''}`}
      data-testid={name}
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
        aria-controls={`${name}-list`}
        onClick={() => setOpenAt(open ? null : pathname)}
        className={`flex min-h-[44px] items-center gap-1 whitespace-nowrap border-0 bg-transparent px-3 py-3 text-[15px] max-sm:px-2 font-semibold ${!here ? 'text-gray-600 hover:text-gray-900' : here.phone ? 'text-gray-900 max-sm:shadow-[inset_0_-3px_0_#0f766e]' : 'text-gray-900 shadow-[inset_0_-3px_0_#0f766e]'}`}
      >
        {!here ? 'More' : here.phone ? (
          <>
            <span className="sm:hidden"><span className="sr-only">More, open: </span>{here.label}</span>
            <span className="max-sm:hidden">More</span>
          </>
        ) : <><span className="sr-only">More, open: </span>{here.label}</>}
        <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
      </button>
      <ul id={`${name}-list`} hidden={!open} className="absolute right-0 top-full z-30 m-0 mt-1 min-w-[200px] list-none rounded-lg border border-gray-200 bg-white p-1 shadow-lg">
        {tabs.map((t) => (
          <li key={t.key} className={t.phone ? 'sm:hidden' : undefined}>
            <NavLink to={t.to} end={t.end} className={({ isActive }) => `flex min-h-[44px] items-center rounded-md px-3 text-[15px] font-semibold hover:bg-gray-100 ${isActive ? 'text-teal-800' : 'text-gray-800'}`}>
              {t.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </div>
  )
}
