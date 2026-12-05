import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { ActiveScreenContext, createActiveScreenStore, useScreenActive } from './ActiveScreen'

function Probe({ id }: { id: string }) {
  return <i>{useScreenActive(id) ? 'in view' : 'not in view'}</i>
}

describe('the screen in view is known by its id, not its position (#1731)', () => {
  it('answers for the screen whose id it holds', () => {
    const store = createActiveScreenStore()
    store.set('sites')
    const html = (id: string) =>
      renderToStaticMarkup(
        <ActiveScreenContext.Provider value={store}>
          <Probe id={id} />
        </ActiveScreenContext.Provider>,
      )
    expect(html('sites')).toContain('>in view<')
    expect(html('over-time')).toContain('>not in view<')
  })

  it('tells its readers when the screen changes, and not when the same screen is set again', () => {
    const store = createActiveScreenStore()
    const heard = vi.fn()
    store.subscribe(heard)
    store.set('sites')
    // A screen before this one dropped out: its position changed, its id did not, so nothing is told.
    store.set('sites')
    expect(heard).toHaveBeenCalledTimes(1)
    store.set('over-time')
    expect(heard).toHaveBeenCalledTimes(2)
    expect(store.get()).toBe('over-time')
  })

  it('has no screen in view before one is set, and falls back to the prop where a story has no store', () => {
    const store = createActiveScreenStore()
    expect(store.get()).toBeNull()
    function Bare({ on }: { on: boolean }) {
      return <i>{useScreenActive('sites', on) ? 'in view' : 'not in view'}</i>
    }
    expect(renderToStaticMarkup(<Bare on />)).toContain('>in view<')
    expect(renderToStaticMarkup(<Bare on={false} />)).toContain('>not in view<')
  })
})
