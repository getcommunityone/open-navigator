import { Briefcase, Cctv, HeartPulse, Home, MapPin, MessageSquare, Music, Scale, Siren, TriangleAlert } from 'lucide-react'
import { LAYER_WORDS, type MapLayer, type PickableLayer } from './mapLayer'

/** The selected option's fill: the Data explorer's slate green, as the site clusters (#2245, #2255). */
const SELECTED = '#354F52'

/**
 * "Comments | Data center locations" (#2233, #2245): the one switch on a data-centers map, a pill toggle with an icon on
 * each side and the selected side filled slate green. Comments stays open where no public comment took a side: it then
 * shades the counties by their meetings (#2407, #2916), rather than handing the reader a layer they didn't pick.
 */
export default function LayerSwitch({ layer, onLayer, locations = 'sites' }: { layer: MapLayer; onLayer: (l: PickableLayer) => void; /** The topic's locations layer: data center sites, or license plate reader cameras (#2229). */ locations?: 'sites' | 'cameras' | 'shelters' | 'jobs' | 'health' | 'crashes' | 'venues' | 'stations' | 'rules' }) {
  const options = [
    { id: 'comments' as const, Icon: MessageSquare },
    locations === 'rules' ? { id: 'rules' as const, Icon: Scale } : locations === 'cameras' ? { id: 'cameras' as const, Icon: Cctv } : locations === 'shelters' ? { id: 'shelters' as const, Icon: Home } : locations === 'jobs' ? { id: 'jobs' as const, Icon: Briefcase } : locations === 'health' ? { id: 'health' as const, Icon: HeartPulse } : locations === 'crashes' ? { id: 'crashes' as const, Icon: TriangleAlert } : locations === 'venues' ? { id: 'venues' as const, Icon: Music } : locations === 'stations' ? { id: 'stations' as const, Icon: Siren } : { id: 'sites' as const, Icon: MapPin },
  ]
  return (
    <span
      role="group"
      aria-label="Show on the map"
      data-layer-switch=""
      style={{ display: 'inline-flex', alignItems: 'stretch', maxWidth: '100%', boxSizing: 'border-box', padding: 3, gap: 2, borderRadius: 9999, background: '#eef1f5', border: '1px solid #c9d1dc' }}
    >
      {options.map(({ id, Icon }) => {
        // #2675: the shelters option is selected while the map draws its locations (internally layer `sites`).
        const on = layer === id || ((id === 'shelters' || id === 'jobs') && layer === 'sites')
        return (
          <button
            key={id}
            type="button"
            aria-pressed={on}
            onClick={() => onLayer(id)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              flex: '0 1 auto',
              // Never narrower than its longest word, so a short label is never clipped; a long one wraps.
              minWidth: 'min-content',
              padding: '5px 12px',
              borderRadius: 9999,
              border: 0,
              background: on ? SELECTED : 'transparent',
              color: on ? '#ffffff' : '#1f2937',
              fontWeight: 700,
              fontSize: '0.9rem',
              lineHeight: 1.2,
              cursor: on ? 'default' : 'pointer',
              // A narrow column (the state map's side panel) wraps the words inside the pill rather than cutting them off.
              textAlign: 'left',
            }}
          >
            <Icon aria-hidden="true" size={16} strokeWidth={2.2} style={{ flex: 'none' }} />
            <span style={{ whiteSpace: 'normal' }}>{LAYER_WORDS[id]}</span>
          </button>
        )
      })}
    </span>
  )
}
