import { useEffect, type ReactNode } from 'react'
import { ClockIcon, DocumentTextIcon, MagnifyingGlassIcon, MapPinIcon } from '@heroicons/react/24/outline'
import type { PanelGroup, PanelOption } from '../../utils/searchPanel'

const ICONS = { recent: ClockIcon, search: MagnifyingGlassIcon, result: DocumentTextIcon, visit: DocumentTextIcon, town: MapPinIcon }

const initials = (label: string) =>
  label.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('')

/** The drop-down under the search box. `active` counts across every group, in order. */
export default function SearchPanel({ groups, active, loading, onPick, onClear, header, footer, id, label = 'Search suggestions' }: {
  /** For the box's `aria-controls`. */
  id?: string
  label?: string
  header?: ReactNode
  footer?: ReactNode
  groups: PanelGroup[]
  active: number
  loading: boolean
  onPick: (option: PanelOption) => void
  onClear: () => void
}) {
  // The highlighted row stays in view when the list is longer than the drop-down.
  useEffect(() => {
    if (active >= 0) document.getElementById(`search-preview-opt-${active}`)?.scrollIntoView?.({ block: 'nearest' })
  }, [active])
  let next = 0
  return (
    <div
      id={id}
      role="listbox"
      aria-label={label}
      // Keeps focus in the box, so a click lands before the drop-down closes.
      onMouseDown={(e) => e.preventDefault()}
      className="absolute left-0 right-0 z-20 mt-2 max-h-[28rem] overflow-y-auto rounded-lg border border-gray-200 bg-white py-2 text-left shadow-xl"
    >
      {header}
      {groups.map((group, g) => (
        <div key={group.title ?? g} role="group" aria-label={group.title}>
          {group.title && (
            <div className="flex items-center justify-between px-4 py-1">
              <span className="text-sm font-semibold text-gray-900">{group.title}</span>
              {group.title === 'Recent' && (
                <button type="button" onClick={onClear} className="min-h-[32px] text-sm font-medium text-gray-600 hover:underline">
                  Clear
                </button>
              )}
            </div>
          )}
          <div className={group.row ? 'flex gap-1 overflow-x-auto px-2 pb-1' : ''}>
            {group.options.map((option) => {
              const index = next++
              const Icon = ICONS[option.icon]
              const shared = {
                id: `search-preview-opt-${index}`,
                role: 'option',
                type: 'button' as const,
                'aria-selected': active === index,
                onClick: () => onPick(option),
              }
              const lit = active === index ? 'bg-primary-50' : 'hover:bg-gray-50'
              return group.row ? (
                <button key={index} {...shared} className={`flex w-24 shrink-0 flex-col items-center gap-1 rounded-lg p-2 ${lit}`}>
                  <span aria-hidden="true" className="flex h-12 w-12 items-center justify-center rounded-full bg-teal-700 text-sm font-semibold text-white">
                    {initials(option.label)}
                  </span>
                  <span className="line-clamp-2 text-center text-xs font-medium text-gray-900">{option.label}</span>
                </button>
              ) : (
                <button key={index} {...shared} data-testid={option.icon === 'town' ? 'search-suggest-town' : undefined} className={`flex min-h-[44px] w-full items-center gap-3 px-4 py-1.5 text-left ${lit}`}>
                  <Icon aria-hidden="true" className="h-5 w-5 shrink-0 text-gray-500" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-gray-900">{option.label}</span>
                    {option.detail && <span className="block truncate text-xs text-gray-600">{option.detail}</span>}
                  </span>
                  {/* Under the Towns heading its own line already says city, town or county. */}
                  {option.kind && option.icon !== 'town' && <span className="shrink-0 text-xs text-gray-500">{option.kind}</span>}
                </button>
              )
            })}
          </div>
        </div>
      ))}
      {loading && <p role="status" className="px-4 py-2 text-sm text-gray-600">Looking for matches…</p>}
      {footer}
    </div>
  )
}
