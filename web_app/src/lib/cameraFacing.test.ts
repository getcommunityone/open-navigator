import { describe, expect, it } from 'vitest'
import { CONE_HALF_ANGLE, CONE_REACH_M, compassWord, conePoints, facingDegreesLine, facingLine, streetViewUrl } from './cameraFacing'

describe('camera facing words (#2954)', () => {
  it('names the nearest of eight compass points', () => {
    expect(compassWord(0)).toBe('north')
    expect(compassWord(45)).toBe('north-east')
    expect(compassWord(165)).toBe('south')
    expect(compassWord(359)).toBe('north')
    expect(compassWord(-90)).toBe('west')
  })

  it('says nothing when the direction is not mapped', () => {
    expect(facingLine(null)).toBeNull()
    expect(facingLine([])).toBeNull()
    expect(facingDegreesLine(undefined)).toBeNull()
  })

  it('reads one, two, three and many directions in plain words', () => {
    expect(facingLine([165])).toBe('Faces south')
    expect(facingLine([90, 270])).toBe('Faces east and west')
    expect(facingLine([0, 90, 180])).toBe('Faces north, east and south')
    expect(facingLine([0, 65, 130, 195, 260, 325])).toBe('Faces 6 ways')
    expect(facingLine([0, 3])).toBe('Faces north')
    expect(facingDegreesLine([90, 270])).toBe('90° and 270° from north, as mapped')
  })
})

describe('the drawn cone', () => {
  const metres = (a: [number, number], b: [number, number]) => {
    const dy = (b[0] - a[0]) * 111_320
    const dx = (b[1] - a[1]) * 111_320 * Math.cos((a[0] * Math.PI) / 180)
    return { d: Math.hypot(dx, dy), bearing: ((Math.atan2(dx, dy) * 180) / Math.PI + 360) % 360 }
  }

  it('starts at the camera and its middle points the mapped way, true on the ground at any latitude', () => {
    for (const lat of [25, 47, 61]) {
      const pts = conePoints(lat, -100, 165)
      expect(pts[0]).toEqual([lat, -100])
      const mid = metres(pts[0], pts[1 + 4])
      expect(mid.bearing).toBeCloseTo(165, 5)
      expect(mid.d).toBeCloseTo(CONE_REACH_M, 3)
    }
  })

  it('spans the half angle either side', () => {
    const pts = conePoints(40, -75, 0)
    expect(metres(pts[0], pts[1]).bearing).toBeCloseTo(360 - CONE_HALF_ANGLE, 5)
    expect(metres(pts[0], pts[pts.length - 1]).bearing).toBeCloseTo(CONE_HALF_ANGLE, 5)
  })
})

describe('Street View link', () => {
  it('opens at the spot looking the mapped way', () => {
    expect(streetViewUrl(47.0057, -120.58627, 165)).toBe(
      'https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=47.005700,-120.586270&heading=165',
    )
    expect(streetViewUrl(47, -120, -10)).toContain('&heading=350')
    expect(streetViewUrl(47, -120, null)).not.toContain('heading')
  })
})
