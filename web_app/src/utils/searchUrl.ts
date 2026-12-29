/**
 * The search page's address is the only place its filters live (#4267). Every control changes it through `patchSearch`,
 * so a filter the control doesn't know about stays, the browser's Back and Forward work, and a copied address opens the
 * same view.
 */

/** `null` or `''` takes a parameter off. Any change but a page change starts again at page 1. */
export type SearchPatch = Record<string, string | null>

export function patchSearch(prev: URLSearchParams, patch: SearchPatch): URLSearchParams {
  const p = new URLSearchParams(prev)
  if (!('page' in patch)) p.delete('page')
  for (const [key, value] of Object.entries(patch)) {
    if (value) p.set(key, value)
    else p.delete(key)
  }
  return p
}

/** Links made before the result types were renamed still work. */
function currentName(type: string): string {
  if (type === 'contacts' || type === 'leader') return 'leaders'
  if (type === 'people' || type === 'person') return 'persons'
  return type
}

/** No result type ticked. Written out, because an address with no `types` means every type. */
const NO_TYPES = 'none'

/** The result types asked for: every type when the address names none of ours. */
export function typesFromUrl(params: URLSearchParams, all: readonly string[]): string[] {
  const raw = params.get('types')
  if (raw === NO_TYPES) return []
  if (raw) {
    const known = raw.split(',').map((t) => currentName(t.trim())).filter((t) => all.includes(t))
    if (known.length > 0) return [...new Set(known)]
  } else if (params.get('jurisdiction_details')) {
    return ['organizations']
  }
  return [...all]
}

/** What `types` should say for these types. */
export function typesParam(types: string[], all: readonly string[]): string | null {
  if (types.length === 0) return NO_TYPES
  return all.every((t) => types.includes(t)) ? null : types.join(',')
}

/**
 * The kind of result `type` names (#5568): '' for `type=all`, or null when it names none of ours, because the Local laws
 * list keeps its own kinds of law there (`type=ordinance`).
 */
export function kindInType(params: URLSearchParams, kinds: readonly string[]): string | null {
  const type = currentName(params.get('type') ?? '')
  if (type === 'all') return ''
  return kinds.includes(type) ? type : null
}

/** The kind of result picked, from `tab` or `type`; '' is All. */
export function kindFromUrl(params: URLSearchParams, kinds: readonly string[]): string {
  const tab = params.get('tab')
  return tab === 'all' ? '' : tab || kindInType(params, kinds) || ''
}

export function pageFromUrl(params: URLSearchParams): number {
  const n = Number.parseInt(params.get('page') ?? '', 10)
  return Number.isFinite(n) && n > 0 ? n : 1
}

/** One filter in force, as a chip names it. */
export interface FilterChip {
  key: string
  label: string
  /** Takes the filter off. */
  remove: () => void
}
