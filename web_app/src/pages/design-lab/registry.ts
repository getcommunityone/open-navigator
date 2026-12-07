// Design lab (#2034): each model's concepts live in ./<model>/{search,map,stories}.tsx and are found by file name.
import { lazy, type ComponentType, type LazyExoticComponent } from 'react'

export const MODELS = ['claude', 'grok', 'openai', 'gemini'] as const
export const CONCEPTS = ['search', 'map', 'stories'] as const
export const WIDTHS = [1440, 768, 390] as const

const pages = import.meta.glob<{ default: ComponentType }>('./*/{search,map,stories}.tsx')
const cache = new Map<string, LazyExoticComponent<ComponentType>>()

export function labPage(model: string, concept: string): LazyExoticComponent<ComponentType> | null {
  const key = `./${model}/${concept}.tsx`
  const load = pages[key]
  if (!load) return null
  if (!cache.has(key)) cache.set(key, lazy(load))
  return cache.get(key)!
}
