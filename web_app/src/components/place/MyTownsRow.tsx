// The reader's towns above a town's page (#5524), shown from two up. Pressing one opens it on the same tab and makes it the
// active town in this browser; the town kept with the account stays.
import type { MouseEvent } from 'react'
import { CheckIcon } from '@heroicons/react/24/outline'
import { Link } from 'react-router-dom'
import { useMyTowns, useSwitchTown } from '../../hooks/useMyTowns'
import type { MyTown } from '../../utils/myTowns'

const chip = (on: boolean) =>
  `inline-flex min-h-[44px] items-center gap-1.5 whitespace-nowrap rounded-full border px-4 text-sm font-semibold ${
    on ? 'border-[#0f766e] bg-[#0f766e] text-white hover:bg-[#115e59]' : 'border-gray-400 bg-white text-gray-800 hover:bg-gray-50'
  }`

export function MyTownsRowView({ towns, hrefOf, onSwitch }: { towns: readonly MyTown[]; hrefOf: (id: string) => string; onSwitch: (id: string) => void }) {
  if (towns.length < 2) return null
  const press = (id: string) => (e: MouseEvent) => {
    // A new tab is a look at the town, not a change of town.
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    onSwitch(id)
  }
  return (
    <nav aria-label="My towns" data-testid="my-towns" className="mb-3 flex items-center gap-3">
      <span className="shrink-0 text-sm font-semibold text-gray-700" aria-hidden="true">My towns</span>
      <ul className="m-0 flex min-w-0 list-none gap-2 overflow-x-auto p-1 [scrollbar-width:thin]">
        {towns.map((t) => (
          <li key={t.id} className="shrink-0">
            <Link to={hrefOf(t.id)} onClick={press(t.id)} aria-current={t.active ? 'true' : undefined} className={chip(t.active)}>
              {t.active && <CheckIcon className="h-4 w-4" aria-hidden="true" />}
              {t.name}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}

export default function MyTownsRow({ hrefOf }: { hrefOf: (id: string) => string }) {
  const { towns } = useMyTowns()
  const switchTown = useSwitchTown()
  // A town whose record can't be read says so on its own page, and the active town stays as it was.
  return <MyTownsRowView towns={towns} hrefOf={hrefOf} onSwitch={(id) => void switchTown(id).catch(() => undefined)} />
}
