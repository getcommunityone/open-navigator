import { describe, expect, it } from 'vitest'
import { placeTownLabels, type TownBubble } from './townLabels'

const frame: [number, number, number, number] = [0, 0, 400, 300]
const size = 12
const town = (id: string, x: number, y: number, r: number, meetings: number): TownBubble => ({ id, x, y, r, text: id, meetings })
const box = (l: { x: number; y: number; anchor: string; text: string }): [number, number, number, number] => {
  const w = l.text.length * size * 0.55
  const x0 = l.anchor === 'start' ? l.x : l.anchor === 'end' ? l.x - w : l.x - w / 2
  return [x0, l.y - size * 0.55, x0 + w, l.y + size * 0.55]
}

describe('town name labels on the state bubble map (#2436)', () => {
  const towns = [town('Birmingham', 200, 150, 20, 9), town('Homewood', 232, 160, 9, 4), town('Hoover', 215, 190, 6, 2), town('Mobile', 60, 250, 8, 2)]

  it('names the towns with room, largest meetings first, and leaves none on a bubble or on another label', () => {
    const labels = placeTownLabels(towns, { size, frame })
    expect(labels.find((l) => l.id === 'Birmingham')).toBeTruthy()
    expect(labels.find((l) => l.id === 'Mobile')).toBeTruthy()
    for (const l of labels) {
      const [x0, y0, x1, y1] = box(l)
      expect(x0).toBeGreaterThanOrEqual(0)
      expect(x1).toBeLessThanOrEqual(400)
      for (const t of towns) {
        const nx = Math.max(x0, Math.min(t.x, x1))
        const ny = Math.max(y0, Math.min(t.y, y1))
        expect(Math.hypot(t.x - nx, t.y - ny)).toBeGreaterThanOrEqual(t.r)
      }
    }
    for (let i = 0; i < labels.length; i++)
      for (let j = i + 1; j < labels.length; j++) {
        const a = box(labels[i]!)
        const b = box(labels[j]!)
        expect(a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1]).toBe(false)
      }
  })

  it('hides a label that has no free spot rather than overlapping', () => {
    const tight = [town('Aaaaaaaaaaaaaaaaaaaaaaaa', 200, 150, 140, 5)]
    expect(placeTownLabels(tight, { size, frame })).toEqual([])
  })

  it('gives the same labels every time, whatever the input order', () => {
    const a = placeTownLabels(towns, { size, frame })
    const b = placeTownLabels([...towns].reverse(), { size, frame })
    expect(b).toEqual(a)
  })
})
