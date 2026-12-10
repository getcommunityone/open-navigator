import { PIN_H, PIN_HEAD_Y, PIN_W } from './siteStreet'

/**
 * A camera's map pin (#2954): the same teardrop as a data center site's street pin (#2886: `PIN_W` x `PIN_H` px, its
 * tip on the camera's point, a white edge and a shadow), in the camera layer's colour, with a white camera in the head.
 */
export function cameraPinHtml(color: string): string {
  const cx = PIN_W / 2
  const r = cx - 2
  const tip = PIN_H - 1.5
  const y = PIN_HEAD_Y
  const drop = `M${cx} ${tip}C${cx - 3} ${tip - 9} ${cx - r} ${y + r * 0.75} ${cx - r} ${y}A${r} ${r} 0 1 1 ${cx + r} ${y}C${cx + r} ${y + r * 0.75} ${cx + 3} ${tip - 9} ${cx} ${tip}Z`
  // a camera body with a lens and a hood, about 13 x 9 px, centred in the head
  const body = `M${cx - 7} ${y - 3.5}h10.5l3.5 -2v11l-3.5 -2h-10.5z`
  return (
    `<span class="camera-pin" data-camera-pin="" style="display:block;width:${PIN_W}px;height:${PIN_H}px;cursor:pointer">` +
    `<svg width="${PIN_W}" height="${PIN_H}" viewBox="0 0 ${PIN_W} ${PIN_H}" style="overflow:visible;filter:drop-shadow(0 2px 3px rgba(0,0,0,.5))" aria-hidden="true">` +
    `<path d="${drop}" fill="${color}" stroke="#ffffff" stroke-width="2.5" stroke-linejoin="round"/>` +
    `<path d="${body}" fill="#ffffff"/>` +
    `<circle cx="${cx - 2}" cy="${y}" r="2.2" fill="${color}"/>` +
    `</svg></span>`
  )
}
