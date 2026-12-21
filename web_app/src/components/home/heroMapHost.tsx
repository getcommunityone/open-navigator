import { createContext, useCallback, useContext, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

/**
 * #1458: the home hero map stays one React tree across topic cards. Data centers, a topic story and a candidate topic
 * each used to mount their own `HomeStoryMap`, so a topic pick remounted 2,240 boxes. The host keeps that tree in a
 * node that moves into whichever card is showing.
 */
interface Host {
  node: HTMLDivElement
  setMap: (node: ReactNode) => void
  setSlot: (el: HTMLElement | null) => void
}

const Ctx = createContext<Host | null>(null)

export function HeroMapHostProvider({ children }: { children: ReactNode }) {
  const nodeRef = useRef<HTMLDivElement | null>(null)
  if (typeof document !== 'undefined' && !nodeRef.current) {
    const d = document.createElement('div')
    d.style.width = '100%'
    nodeRef.current = d
  }
  const node = nodeRef.current
  const [map, setMap] = useState<ReactNode>(null)
  const setSlot = useCallback((el: HTMLElement | null) => {
    const host = nodeRef.current
    if (!host) return
    // Stay in the document if a slot unmounts, so 2,240 boxes are never detached (#1458).
    if (el) {
      if (host.parentElement !== el) el.appendChild(host)
    } else if (host.parentElement) {
      host.parentElement.removeChild(host)
    }
  }, [])
  const value = useMemo(() => (node ? { node, setMap, setSlot } : null), [node, setSlot])
  return (
    <Ctx.Provider value={value}>
      {children}
      {map && node ? createPortal(map, node) : null}
    </Ctx.Provider>
  )
}

/** Empty layout slot: the host moves the live map node here. */
export function HeroMapSlot() {
  const ctx = useContext(Ctx)
  const ref = useCallback(
    (el: HTMLDivElement | null) => {
      ctx?.setSlot(el)
    },
    [ctx],
  )
  return <div className="home-story-map" ref={ref} />
}

/** Cards call this with the map they would have rendered; the host keeps the previous tree until the next card registers.
 *  Pass `undefined` to leave the current map alone (the parent does this while a child card owns the map). */
export function useHeroMap(map: ReactNode | undefined) {
  const ctx = useContext(Ctx)
  useLayoutEffect(() => {
    if (map !== undefined) ctx?.setMap(map)
  }, [ctx, map])
}
