// The quieter actions of a town's page behind one button (#5790): Save, this county on the map, another town's page and, signed in,
// the towns and topics the reader follows. The strip under the photo keeps the two that matter most.
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import { EllipsisHorizontalIcon } from '@heroicons/react/24/outline'

export default function TownMenu({ name, children }: {
  /** The town, for the button's name: the tabs have a More of their own. */
  name: string
  children: ReactNode
}) {
  const { pathname } = useLocation()
  // Open for one address only, so following a link closes it.
  const [openAt, setOpenAt] = useState<string | null>(null)
  const open = openAt === pathname
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const id = useId()
  useEffect(() => {
    if (!open) return
    const outside = (e: PointerEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpenAt(null)
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [open])
  return (
    <div
      ref={box}
      className="relative shrink-0 max-sm:order-1"
      data-testid="town-menu"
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
        aria-controls={id}
        aria-label={`More for ${name}: save, map, another town`}
        title="Save, map, another town"
        onClick={() => setOpenAt(open ? null : pathname)}
        className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-gray-400 bg-white text-gray-800 hover:bg-gray-50"
      >
        <EllipsisHorizontalIcon className="h-6 w-6" aria-hidden="true" />
      </button>
      <div id={id} hidden={!open} className="absolute right-0 top-full z-30 mt-1 w-[260px] max-w-[calc(100vw-32px)] rounded-lg border border-gray-200 bg-white p-2 shadow-lg" data-testid="town-actions">
        {children}
      </div>
    </div>
  )
}
