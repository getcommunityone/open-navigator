/** A small trend line with a dot on the latest point; nothing with fewer than two points. */
export default function KpiSparkline({
  points,
  width = 80,
  height = 32,
}: {
  points: { x: number; y: number }[]
  width?: number
  height?: number
}) {
  if (points.length < 2) return null
  const xs = points.map((p) => p.x)
  const ys = points.map((p) => p.y)
  const xMin = Math.min(...xs)
  const xMax = Math.max(...xs)
  const yMin = Math.min(...ys)
  const yMax = Math.max(...ys)
  const xRange = xMax - xMin || 1
  const yRange = yMax - yMin || 1
  const pad = 2
  const innerW = width - pad * 2
  const innerH = height - pad * 2
  const xy = points.map((p) => [
    pad + ((p.x - xMin) / xRange) * innerW,
    pad + innerH - ((p.y - yMin) / yRange) * innerH,
  ])
  const d = xy
    .map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`)
    .join(' ')
  const [lx, ly] = xy[xy.length - 1]
  return (
    <svg width={width} height={height} className="block" aria-hidden="true">
      <path
        d={d}
        fill="none"
        stroke="#0284c7"
        strokeWidth={1.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx={lx} cy={ly} r={2} fill="#0284c7" />
    </svg>
  )
}
