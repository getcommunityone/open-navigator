// The recording's own still, filling the card before Play (#5520). It is a picture from YouTube or the Internet Archive, not the player, so the
// card's words may sit on it; once the player loads, nothing does.
import { useState } from 'react'
import { archiveStill, INITIAL_THUMBNAIL_STATE, onThumbnailError, onThumbnailLoad, youtubeThumbnailCandidates } from '../../lib/youtubeThumbnail'

export default function ReelStill({ videoId, player = 'youtube', mediaUrl = null }: { videoId: string; player?: 'youtube' | 'file' | 'vimeo'; mediaUrl?: string | null }) {
  const [state, setState] = useState(INITIAL_THUMBNAIL_STATE)
  const archive = player === 'file' ? archiveStill(mediaUrl) : null
  const src = (player === 'youtube' ? youtubeThumbnailCandidates(videoId) : archive ? [archive] : [])[state.idx]
  return (
    <div className="absolute inset-0 overflow-hidden" aria-hidden="true" data-testid="reel-still">
      {src && (
        <img
          key={src}
          src={src}
          alt=""
          draggable={false}
          // The two smaller stills are 4:3 with black bars above and below the picture: enlarged by a third, the bars are out of view.
          className={`h-full w-full object-cover ${player === 'youtube' && state.idx > 0 ? 'scale-[1.34]' : ''}`}
          onLoad={(e) => {
            const { naturalWidth } = e.currentTarget
            setState((s) => onThumbnailLoad(s, { naturalWidth }))
          }}
          onError={() => setState(onThumbnailError)}
        />
      )}
      {/* Dark at the top and bottom, where the words are, so white text reads on any picture. */}
      <div className="absolute inset-0 bg-gradient-to-b from-black/75 via-black/25 via-35% to-black/95" />
    </div>
  )
}
