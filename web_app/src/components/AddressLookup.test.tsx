import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { SchoolDistrictTile, StatePicker, stateLocation } from './AddressLookup'

describe('Pick a state (#2947)', () => {
  it('lists the 50 states plus DC, without territories', () => {
    const h = renderToStaticMarkup(<StatePicker onPick={() => {}} />)
    expect((h.match(/<option/g) ?? []).length).toBe(52) // placeholder + 51
    expect(h).toContain('>Alabama</option>')
    expect(h).toContain('>District of Columbia</option>')
    expect(h).not.toContain('Puerto Rico')
  })

  it('picking a state reports that state only', () => {
    const onPick = vi.fn()
    const el = StatePicker({ onPick }) as any
    const select = el.props.children[1]
    select.props.onChange({ target: { value: 'AL' } })
    select.props.onChange({ target: { value: '' } })
    expect(onPick).toHaveBeenCalledTimes(1)
    expect(onPick).toHaveBeenCalledWith('AL')
  })

  it('saves a state with no city, county or zip', () => {
    expect(stateLocation('AL')).toMatchObject({ state: 'AL', city: '', county: '', granularity: 'state' })
  })
})

describe('School district tile (#4105)', () => {
  it('shows a real resolved school district', () => {
    const h = renderToStaticMarkup(<SchoolDistrictTile name="Tuscaloosa City School District" />)
    expect(h).toContain('Tuscaloosa City School District')
    expect(h).toContain('School District')
  })

  it('with no school district, shows nothing and never a name built from the city', () => {
    expect(renderToStaticMarkup(<SchoolDistrictTile name={undefined} />)).toBe('')
    expect(renderToStaticMarkup(<SchoolDistrictTile name="  " />)).toBe('')
    expect(renderToStaticMarkup(<SchoolDistrictTile name={null} />)).not.toContain('Unified')
  })
})
