// The reader's towns above a town's page (#5524), shown from two up. Pressing one opens it on the same tab and makes it the
// active town in this browser; the town kept with the account stays. On a town's page the town shown is the one marked (#5776).
import { useEffect, useRef, type MouseEvent, type Ref } from 'react'
import { CheckIcon } from '@heroicons/react/24/outline'
import { Link } from 'react-router-dom'
import { useMyTowns, useSwitchTown } from '../../hooks/useMyTowns'
import { sameTown, type MyTown, type NamedTown } from '../../utils/myTowns'

const chip = (on: boolean) =>
  `inline-flex min-h-[44px] items-center gap-1.5 whitespace-nowrap rounded-full border px-4 text-sm font-semibold ${
    on ? 'border-[#0f766e] bg-[#0f766e] text-white hover:bg-[#115e59]' : 'border-gray-400 bg-white text-gray-800 hover:bg-gray-50'
  }`

/** The town's page: the same tab when we have its id, else the page that finds a town by name. */
// eslint-disable-next-line react-refresh/only-export-components
export function townHref(t: MyTown, hrefOf: (id: string) => string): string {
  return t.id ? hrefOf(t.id) : `/your-town?${new URLSearchParams({ state: t.stateCode, city: t.name })}`
}

export function MyTownsRowView({ towns, hrefOf, onSwitch, shown, listRef }: {
  towns: readonly MyTown[]
  hrefOf: (id: string) => string
  onSwitch: (town: MyTown) => void
  /** The town the page is about. Without one, the mark is on the reader's active town. */
  shown?: NamedTown
  listRef?: Ref<HTMLUListElement>
}) {
  if (towns.length < 2) return null
  const isOn = (t: MyTown) => (shown ? sameTown(t, shown) : t.active)
  const press = (t: MyTown) => (e: MouseEvent) => {
    // A new tab is a look at the town, not a change of town.
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    onSwitch(t)
  }
  return (
    <nav aria-label="My towns" data-testid="my-towns" className="mb-3 flex items-center gap-3">
      <span className="shrink-0 text-sm font-semibold text-gray-700 max-sm:hidden" aria-hidden="true">My towns</span>
      <ul ref={listRef} className="m-0 flex min-w-0 list-none gap-2 overflow-x-auto p-1 [scrollbar-width:thin]">
        {towns.map((t) => (
          <li key={t.label + (t.id ?? '')} className="shrink-0">
            <Link to={townHref(t, hrefOf)} onClick={press(t)} aria-current={isOn(t) ? (shown ? 'page' : 'true') : undefined} className={chip(isOn(t))}>
              {isOn(t) && <CheckIcon className="h-4 w-4" aria-hidden="true" />}
              {t.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}

export default function MyTownsRow({ hrefOf, shown }: { hrefOf: (id: string) => string; shown?: NamedTown }) {
  const { towns } = useMyTowns()
  const switchTown = useSwitchTown()
  const list = useRef<HTMLUListElement>(null)
  // With more towns than fit, the marked one is brought into view, sideways only.
  useEffect(() => {
    const ul = list.current
    const on = ul?.querySelector<HTMLElement>('[aria-current]')
    if (ul && on) ul.scrollLeft += on.getBoundingClientRect().left - ul.getBoundingClientRect().left - (ul.clientWidth - on.offsetWidth) / 2
  }, [towns, shown?.id, shown?.name])
  return <MyTownsRowView towns={towns} hrefOf={hrefOf} onSwitch={switchTown} shown={shown} listRef={list} />
}
