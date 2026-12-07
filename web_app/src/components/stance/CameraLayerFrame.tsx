import { lazy, Suspense, type ReactNode } from 'react'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { CAMERA_COLOR } from './cameraColor'

const CameraClusterMap = lazy(() => import('./CameraClusterMap'))

/** The key for the camera layer: what a pin and a bubble mean, from the same colour the map draws. */
export const CAMERA_KEY: readonly LegendItem[] = [
  { key: 'camera', label: 'A license plate reader camera', color: CAMERA_COLOR, shape: 'dot', className: 'folio-dot-ring' },
  { key: 'camera-group', label: 'Cameras grouped where they crowd (the number is how many); zoom in to separate them', color: CAMERA_COLOR, shape: 'ring' },
]

/** The national key: one bubble per state. */
export const CAMERA_STATE_KEY: readonly LegendItem[] = [
  { key: 'camera-state', label: 'Cameras in a state (the number is how many); click a state to see each camera', color: CAMERA_COLOR, shape: 'ring' },
]

/**
 * The "Camera locations" layer of a license plate reader topic map (#2229): the same frame as the comments map (title,
 * key, the Show switch) around clustered pins of every camera DeFlock mapped, credited to OpenStreetMap and DeFlock.
 */
export default function CameraLayerFrame({ stateCode = null, scopeLabel, controls, note, onPickState }: { stateCode?: string | null; scopeLabel: string; controls: ReactNode; note?: string | null; /** National map: a state's bubble opens that state. */ onPickState?: (stateCode: string) => void }) {
  return (
    <figure className="stance-map stance-map--cameras" data-layer="cameras">
      <ChartFrame
        title={`License plate reader cameras · ${scopeLabel}`}
        caption="Flock Safety and other automated license plate readers, as mapped by DeFlock volunteers on OpenStreetMap"
        legend={stateCode ? CAMERA_KEY : CAMERA_STATE_KEY}
        controls={controls}
        source={
          <span data-camera-credit="">
            Camera locations © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> ·{' '}
            <a href="https://deflock.org/">DeFlock</a> (ODbL)
          </span>
        }
      >
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the camera map…</div>}>
          <CameraClusterMap stateCode={stateCode} scopeLabel={scopeLabel} onPickState={onPickState} />
        </Suspense>
      </ChartFrame>
      {note && <p className="stance-note" data-layer-note="cameras">{note}</p>}
    </figure>
  )
}
