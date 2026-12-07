import { LAYER_WORDS, type MapLayer, type PickableLayer } from './mapLayer'

/**
 * "Show: Comments · Data center locations" (#2233): the one switch on a data-centers map. Comments is off where no public
 * comment took a side, so the reader never picks an empty map.
 */
export default function LayerSwitch({ layer, hasSides, onLayer, locations = 'sites' }: { layer: MapLayer; hasSides: boolean; onLayer: (l: PickableLayer) => void; /** The topic's locations layer (#2229): data center sites, or license plate reader cameras. */ locations?: 'sites' | 'cameras' }) {
  return (
    <span className="stance-layer-switch" role="group" aria-label="Show on the map" data-layer-switch="" style={{ display: 'inline-flex', alignItems: 'baseline', gap: '0.6em', flexWrap: 'wrap' }}>
      <span className="stance-layer-switch__label">Show:</span>
      {(['comments', locations] as const).map((l) => {
        const off = l === 'comments' && !hasSides
        return (
          <button
            key={l}
            type="button"
            className="folio-link-btn"
            aria-pressed={layer === l}
            disabled={off}
            title={off ? 'No public comments took a side here yet' : undefined}
            onClick={() => onLayer(l)}
            style={{ fontWeight: layer === l ? 700 : 400, textDecoration: layer === l ? 'none' : undefined, opacity: off ? 0.45 : 1 }}
          >
            {LAYER_WORDS[l]}
          </button>
        )
      })}
    </span>
  )
}
