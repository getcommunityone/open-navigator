import { createContext, useContext, useEffect, useId, useState, useSyncExternalStore, type ReactNode } from 'react'
import { createLoadingStore, type LoadingStore } from './loadingStore'
import Spinner from './Spinner'
import { SLOW_AFTER_MS } from './words'
import './loading.css'

const Ctx = createContext<LoadingStore | null>(null)

/** A load shorter than this is never read out. */
const SPEAK_AFTER_MS = 500

/**
 * The page's one spoken loading status (#3687): an always-mounted screen-reader region that says what is loading, once, and
 * empties when everything has arrived. A handover from one loader to the next is not read out again.
 */
export function LoadingStatusProvider({ children }: { children: ReactNode }) {
  const [store] = useState(createLoadingStore)
  return (
    <Ctx.Provider value={store}>
      {children}
      <SpokenStatus store={store} />
    </Ctx.Provider>
  )
}

function SpokenStatus({ store }: { store: LoadingStore }) {
  const loading = useSyncExternalStore(store.subscribe, () => store.holder() != null, () => false)
  const [spoken, setSpoken] = useState('')
  useEffect(() => {
    if (!loading) return setSpoken('')
    const t = setTimeout(() => setSpoken(store.holder()?.text ?? ''), SPEAK_AFTER_MS)
    return () => clearTimeout(t)
  }, [loading, store])
  return (
    <div className="sr-only" role="status" data-loading-status="">
      {spoken}
    </div>
  )
}

const noSubscribe = () => () => {}

/**
 * For every loader in the kit. `showLine`: the load is slow and this loader is the one that says so. `ownStatus`: no
 * provider is above it, so it carries its own screen-reader status.
 */
export function useLoadingLine({ text, slowAfterMs = SLOW_AFTER_MS, active = true }: { text: string; slowAfterMs?: number; active?: boolean }): { showLine: boolean; ownStatus: boolean } {
  const store = useContext(Ctx)
  const id = useId()
  const [slow, setSlow] = useState(slowAfterMs <= 0)
  useEffect(() => {
    if (slowAfterMs <= 0) return
    setSlow(false)
    if (!active) return
    const t = setTimeout(() => setSlow(true), slowAfterMs)
    return () => clearTimeout(t)
  }, [active, slowAfterMs])
  useEffect(() => (store && active ? store.add(id, text) : undefined), [store, active, id, text])
  const holds = useSyncExternalStore(store?.subscribe ?? noSubscribe, () => store == null || store.holder()?.id === id, () => store == null)
  return { showLine: active && slow && holds, ownStatus: store == null }
}

/** The spinner and the slow line: for the eye only, because the status region (or the loader's own status) says the same words. */
export function LoadingLine({ show, text, className = '' }: { show: boolean; text: string; className?: string }) {
  return show ? (
    <p className={`ld-line${className ? ` ${className}` : ''}`} aria-hidden="true" data-loading-line="">
      <Spinner />
      <span>{text}</span>
    </p>
  ) : null
}

/** The status of a loader with no provider above it. */
export function OwnStatus({ show, text }: { show: boolean; text: string }) {
  return show ? (
    <span className="sr-only" role="status">
      {text}
    </span>
  ) : null
}
