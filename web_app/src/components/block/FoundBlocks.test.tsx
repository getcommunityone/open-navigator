// #6107: the blocks at a corner or an address. Test-only places: nothing here is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { viewOf, type FoundPlace } from '../../utils/cornerPicture'
import FoundBlocks from './FoundBlocks'

const STEP = 0.001
const ring = (x: number, y: number): [number, number][] =>
  [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]].map(([a, b]) => [-87 + a! * STEP, 33 + b! * STEP])
const block = (n: number, x: number, y: number, side: string | null, name: string | null) => ({
  geoid: `99001000100100${n}`, side, name, longitude: -87 + (x + 0.5) * STEP, latitude: 33 + (y + 0.5) * STEP, outline: [ring(x, y)],
})
const line = (name: string, a: [number, number], b: [number, number]) => ({
  name, lines: [[a, b].map(([x, y]) => [-87 + x * STEP, 33 + y * STEP] as [number, number])],
})
const corner: FoundPlace = {
  matched: true, kind: 'corner', label: 'Elm Ave & 2nd St, Testville, ZZ 99999', corner: [-87, 33],
  blocks: [
    block(1, 0, 0, 'northeast', 'the Census block bounded by 2nd St, 3rd St, Ash Ave and Elm Ave'),
    block(2, 0, -1, 'southeast', 'the Census block along 2nd St'),
    block(3, -1, -1, 'southwest', null),
  ],
  streets: [line('2nd St', [-3, 0], [3, 0]), line('State Rte 9', [-3, 0], [3, 0]), line('Elm Ave', [0, -3], [0, 3])],
}
const html = (place: FoundPlace, picked: string | null = null) => renderToStaticMarkup(<FoundBlocks place={place} picked={picked} onPick={() => {}} />)

describe('FoundBlocks', () => {
  it('names each block by its side of the corner and its streets, never a tract number', () => {
    const out = html(corner)
    expect(out).toContain('Which of these 3 blocks is yours?')
    expect(out).toContain('Northeast of the corner')
    expect(out).toContain('2nd St, 3rd St, Ash Ave and Elm Ave<')
    expect(out).toContain('Census block 1003')
    expect(out.match(/<button/g)).toHaveLength(3)
    expect(out).not.toMatch(/tract/i)
  })

  it('marks the one picked', () => {
    expect(html(corner, '990010001001002').match(/aria-pressed="true"/g)).toHaveLength(1)
  })

  it('an address shows its one block and asks nothing', () => {
    const out = html({ ...corner, kind: 'address', label: '1 Test St, Testville, ZZ 99999', corner: null, blocks: [{ ...corner.blocks![0]!, side: null }] })
    expect(out).toContain('Your block: 2nd St, 3rd St, Ash Ave and Elm Ave')
    expect(out).toContain('1 Test St, Testville, ZZ 99999')
    expect(out).not.toContain('<button')
    expect(out).toContain('Opening the map')
  })

  it('still names and lists the blocks when there is no outline to draw', () => {
    const out = html({ ...corner, blocks: corner.blocks!.map((b) => ({ ...b, outline: [] })), streets: [] })
    expect(out).not.toContain('Opening the map')
    expect(out.match(/<button/g)).toHaveLength(3)
  })
})

describe('viewOf', () => {
  it('puts each number inside its block, near the corner', () => {
    const [ne, se, sw] = viewOf(corner)!.blocks.map((b) => b.at)
    expect(ne![0]).toBeGreaterThan(33)
    expect(ne![1]).toBeGreaterThan(-87)
    expect(se![0]).toBeLessThan(33)
    expect(se![1]).toBeGreaterThan(-87)
    expect(sw![1]).toBeLessThan(-87)
    expect(viewOf(corner)!.corner).toEqual([33, -87])
  })

  it('shows all of a big block at an address, so its own streets are on the map', () => {
    const wide = ring(0, 0).map(([x, y]) => [-87 + (x + 87) * 25, 33 + (y - 33) * 25] as [number, number]) // about 2.3 by 2.8 km
    const [[south, west], [north, east]] = viewOf({ ...corner, kind: 'address', corner: null, blocks: [{ ...corner.blocks![0]!, outline: [wide] }] })!.box
    expect([south, west, north, east].map((n) => Number(n.toFixed(4)))).toEqual([33, -87, 33.025, -86.975])
  })

  it('a corner of big blocks still opens close to the corner', () => {
    const big = corner.blocks!.map((b) => ({ ...b, latitude: 33 + (b.latitude - 33) * 40, longitude: -87 + (b.longitude + 87) * 40 }))
    const [[south], [north]] = viewOf({ ...corner, blocks: big })!.box
    expect((north - south) * 111_320).toBeCloseTo(600, 0)
  })
})
