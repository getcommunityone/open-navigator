// The recording's own still, filling the card before Play (#5520). It is a picture from YouTube, not the player, so the
// card's words may sit on it; once the player loads, nothing does. When every YouTube still fails or returns the 120x90
// unavailable placeholder (#5785), ``onMissing`` lets Reels move straight to the next clip without showing a black card.
import { useEffect, useRef, useState } from 'react'
import { INITIAL_THUMBNAIL_STATE, onThumbnailError, onThumbnailLoad, youtubeThumbnailCandidates } from '../../lib/youtubeThumbnail'
import { isStillExhausted } from './missingStill'

export default function ReelStill({ videoId, player = 'youtube', onMissing }: {
  videoId: string
  player?: 'youtube' | 'file'
  onMissing?: () => void
}) {
  const [state, setState] = useState(INITIAL_THUMBNAIL_STATE)
  const candidates = player === 'youtube' ? youtubeThumbnailCandidates(videoId) : []
  const src = candidates[state.idx]
  const missing = isStillExhausted(player, videoId, state)
  const reported = useRef(false)
  const onMissingRef = useRef(onMissing)
  onMissingRef.current = onMissing
  useEffect(() => {
    if (missing && !reported.current) {
      reported.current = true
      onMissingRef.current?.()
    }
  }, [missing])
  return (
    <div className="absolute inset-0 overflow-hidden" aria-hidden="true" data-testid="reel-still">
      {src && (
        <img
          key={src}
          src={src}
          alt=""
          draggable={false}
          // The two smaller stills are 4:3 with black bars above and below the picture: enlarged by a third, the bars are out of view.
          className={`h-full w-full object-cover ${state.idx > 0 ? 'scale-[1.34]' : ''}`}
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
