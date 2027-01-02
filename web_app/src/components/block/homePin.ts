import L from 'leaflet'

/** The reader's home on a map: a dark house, so it is never taken for one of the places. */
export const homeIcon = () =>
  L.divIcon({
    className: '',
    iconSize: [36, 36],
    html: '<span data-home-pin style="display:flex;width:36px;height:36px;align-items:center;justify-content:center;border-radius:9999px;border:3px solid #fff;background:#111827;box-shadow:0 1px 5px rgba(0,0,0,.5)"><svg viewBox="0 0 24 24" width="20" height="20" fill="#fff" aria-hidden="true"><path d="M12 3 2.5 11.2l1.3 1.5L5 11.7V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1v-8.3l1.2 1 1.3-1.5z"/></svg></span>',
  })
