/**
 * How tall a chart would be drawn at another width, for the phone fit (#1731).
 *
 * A chart that lays itself out from its box's width (`useChartWidth`) is one step behind its box: the width is read, kept
 * in state, and drawn on a later frame. The phone fit (`useScreenFit`) zooms the figure that holds the chart, which
 * changes that width, so whatever it measures in the meantime is the old drawing in the new box, and a zoom chosen from
 * it is wrong. The fit then corrected itself two or three times while the reader watched.
 *
 * A chart registers its `<svg>`, the element its width is read from, and a function from that element's width to the
 * height the `<svg>` will have once it is drawn for it. The fit asks that function instead of waiting for the drawing.
 * A chart that doesn't register is measured as it stands, as before.
 */
export interface FitHeight {
  /** The element whose `clientWidth` the chart lays itself out for. */
  host: Element
  /** The height of the chart's `<svg>`, in its own CSS pixels, when `host` is this wide. */
  heightAt: (hostWidth: number) => number
  /**
   * Draw the chart for the width `host` has now, at once. The fit calls it after it has set a zoom, so the chart is drawn
   * for its new width in the same frame; without it the chart notices a frame later, and that frame shows the old drawing
   * in the new box. Must not be called while React is rendering or committing.
   */
  resync?: () => void
}

/** Marks a registered `<svg>` so the fit can find the charts inside a block. */
export const FIT_HEIGHT_ATTR = 'data-fit-height'

const registry = new WeakMap<Element, FitHeight>()

/** Register a chart's `<svg>`. Returns the function that withdraws it (an effect's cleanup). */
export function registerFitHeight(svg: Element | null, host: Element | null, heightAt: (hostWidth: number) => number, resync?: () => void): () => void {
  if (!svg || !host) return () => {}
  const entry: FitHeight = { host, heightAt, resync }
  registry.set(svg, entry)
  svg.setAttribute?.(FIT_HEIGHT_ATTR, '')
  return () => {
    // A chart that registered again (new data) keeps its newer answer when the older effect cleans up.
    if (registry.get(svg) !== entry) return
    registry.delete(svg)
    svg.removeAttribute?.(FIT_HEIGHT_ATTR)
  }
}

export function fitHeightOf(svg: Element): FitHeight | undefined {
  return registry.get(svg)
}

/**
 * The height of an `<svg>` that fills its box's width and whose drawing is `boxHeight` tall in a drawing as wide as the
 * box, never narrower than `minWidth` (#1359). For a chart with a fixed drawing height (the trend chart's 240) this is
 * that height whatever the width, and less only in a box narrower than the narrowest drawing.
 */
export function filledSvgHeight(hostWidth: number, boxHeight: number, minWidth: number): number {
  if (!(hostWidth > 0)) return 0
  return (hostWidth * boxHeight) / Math.max(minWidth, hostWidth)
}
