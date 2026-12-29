// @vitest-environment jsdom
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import ExplorerMapLayout from './ExplorerMapLayout'
import MapPickers from './MapPickers'
import MapStatusBar from './MapStatusBar'

const noop = () => {}
const pickers = (over: Partial<Parameters<typeof MapPickers>[0]> = {}) => (
    <MapPickers
      states={[{ value: '01', label: 'Alabama' }]}
      state=""
      onState={noop}
      counties={[]}
      county=""
      onCounty={noop}
      years={['2022', '2023', '2024']}
      year="2024"
      onYear={noop}
      yearHelp="Which year"
      playing={false}
      onPlay={noop}
      numbers="raw"
      onNumbers={noop}
      view="filled"
      onView={noop}
      scale="linear"
      onScale={noop}
      {...over}
    />
)
const draw = (over: Partial<Parameters<typeof MapPickers>[0]> = {}) => renderToStaticMarkup(pickers(over))
const labels = (html: string) => [...html.matchAll(/<label[^>]*>([^<]*)<\/label>/g)].map((m) => m[1])

describe('MapPickers (#5538)', () => {
  it('has State and Year in plain sight, and County once a state is open', () => {
    expect(labels(draw())).toEqual(['State', 'Year'])
    expect(labels(draw({ state: '01', counties: [{ value: '01125', label: 'Tuscaloosa' }] }))).toEqual(['State', 'County', 'Year'])
  })

  it('ties every label to its picker', () => {
    const html = draw({ state: '01', counties: [{ value: '01125', label: 'Tuscaloosa' }] })
    const fors = [...html.matchAll(/<label for="([^"]+)"/g)].map((m) => m[1])
    const ids = [...html.matchAll(/<select id="([^"]+)"/g)].map((m) => m[1])
    expect(ids).toEqual(fors)
    expect(new Set(ids).size).toBe(3)
  })

  it('starts the State list with the whole country and the Year list with the newest', () => {
    const html = draw()
    expect(html.indexOf('United States')).toBeLessThan(html.indexOf('Alabama'))
    expect(html.indexOf('>2024<')).toBeLessThan(html.indexOf('>2022<'))
  })

  it('shows at every width: nothing in it waits for a wide screen', () => {
    expect(draw()).not.toMatch(/class="[^"]*(?<![\w:-])hidden (sm|md|lg|xl):/)
  })

  it('keeps the other options closed until they are asked for', () => {
    const html = draw()
    expect(html).toMatch(/aria-expanded="false"[^>]*>More map options</)
    expect(html).not.toContain('Compared with the average of the states')
  })

  it('says why a kind of number is off, and turns only that one off', () => {
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true })
    const host = document.createElement('div')
    const root = createRoot(host)
    const open = (over: Parameters<typeof pickers>[0]) => act(() => root.render(pickers(over)))
    open({ noCompare: 'not available for counts.' })
    act(() => [...host.querySelectorAll('button')].find((b) => b.textContent === 'More map options')!.click())
    const button = (name: string) => [...host.querySelectorAll('button')].find((b) => b.textContent === name)!
    const compare = button('Compared with the average of the states')
    expect(compare.disabled).toBe(true)
    expect(button('Change from last year').disabled).toBe(false)
    expect([...host.querySelectorAll('span[id]')].find((s) => s.id === compare.getAttribute('aria-describedby'))?.textContent).toBe('Compared with the average of the states: not available for counts.')
    open({ noCompare: 'not available for counts.', noChange: 'we have no figures for 2008.' })
    expect(button('Change from last year').disabled).toBe(true)
    expect(host.textContent).toContain('Change from last year: we have no figures for 2008.')
    open({})
    expect(button('Compared with the average of the states').disabled).toBe(false)
    act(() => root.unmount())
  })

  it('plays the years only when there are two or more', () => {
    expect(draw()).toContain('Play years')
    expect(draw({ playing: true })).toContain('Pause')
    expect(draw({ years: ['2024'] })).not.toContain('Play years')
  })

  it('makes every picker 44 pixels tall', () => {
    const selects = [...draw().matchAll(/<select[^>]*class="([^"]*)"/g)].map((m) => m[1]!)
    expect(selects).toHaveLength(2)
    for (const c of selects) expect(c).toMatch(/(?<![\w:-])h-11(?![\w-])/)
  })
})

describe('the local government maps (#5538)', () => {
  const states = (state: string | null) =>
    renderToStaticMarkup(<ExplorerMapLayout map={(bar) => bar} state={state} onState={noop} status="" aside={null} />)

  it('offer Puerto Rico only when a link has opened it: the map has no outline for it', () => {
    expect(states(null)).toContain('>Alabama<')
    expect(states(null)).not.toContain('>Puerto Rico<')
    expect(states('PR')).toContain('>Puerto Rico<')
  })
})

describe('MapStatusBar (#5538)', () => {
  it('says where the reader is and what to do next', () => {
    const html = renderToStaticMarkup(<MapStatusBar level="Nation" status="Pick any state to open it." />)
    expect(html).toContain('Nation')
    expect(html).toContain('Pick any state to open it.')
    expect(html).not.toContain('<button')
  })

  it('offers the way back once a place is open', () => {
    const html = renderToStaticMarkup(<MapStatusBar level="State" status="Alabama" onReset={noop} />)
    expect(html).toMatch(/<button[^>]*min-h-11[^>]*>\s*Back to the United States/)
  })
})
