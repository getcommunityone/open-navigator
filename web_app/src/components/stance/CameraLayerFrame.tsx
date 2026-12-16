import { lazy, Suspense, useState, type ReactNode } from 'react'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { CAMERA_COLOR } from './cameraColor'
import { areaKey } from './areaKey'

const CameraClusterMap = lazy(() => import('./CameraClusterMap'))

/** The key for the camera layer: what a pin and a bubble mean, from the same colour the map draws. */
export const CAMERA_KEY: readonly LegendItem[] = [
  { key: 'camera', label: 'A license plate reader camera; click it for its details and Street View', color: CAMERA_COLOR, shape: 'dot', className: 'folio-dot-ring' },
  { key: 'camera-facing', label: 'The way it faces, as mapped (up close; the cone’s length and width are a drawing)', color: CAMERA_COLOR, shape: 'triangle' },
  { key: 'camera-group', label: 'Cameras in a county, or grouped where they crowd (the number is how many); click to see them on the street', color: CAMERA_COLOR, shape: 'ring' },
]

/**
 * The "Camera locations" layer of a license plate reader topic map (#2229): the same frame as the comments map (title,
 * key, the Show switch) around clustered pins of every camera DeFlock mapped, credited to OpenStreetMap and DeFlock.
 */
export default function CameraLayerFrame({ stateCode = null, scopeLabel, controls, note }: { stateCode?: string | null; scopeLabel: string; controls: ReactNode; note?: string | null }) {
  // #4023: the key names the shaded shapes while they are drawn, and drops them once the road map takes over.
  const [street, setStreet] = useState(false)
  return (
    <figure className="stance-map stance-map--cameras" data-layer="cameras">
      <ChartFrame
        title={`License plate reader cameras · ${scopeLabel}`}
        caption="Flock Safety and other automated license plate readers, as mapped by DeFlock volunteers on OpenStreetMap"
        legend={street ? CAMERA_KEY : [areaKey(stateCode), ...CAMERA_KEY]}
        controls={controls}
        source={
          <span data-camera-credit="">
            Camera locations © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> ·{' '}
            <a href="https://deflock.org/">DeFlock</a> (ODbL)
          </span>
        }
      >
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the camera map…</div>}>
          <CameraClusterMap stateCode={stateCode} scopeLabel={scopeLabel} onStreet={setStreet} />
        </Suspense>
      </ChartFrame>
      {note && <p className="stance-note" data-layer-note="cameras">{note}</p>}
    </figure>
  )
}
