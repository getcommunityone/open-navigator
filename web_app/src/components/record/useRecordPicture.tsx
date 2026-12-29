// The picture at the top of a decision's or a meeting's page (#5569): a still from the meeting's own recording, else the
// town's freely licensed photo with its credit, else none (the top stays plain teal). Never a stock picture.
import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchPlacePhoto } from '../../api/placePhoto'
import { INITIAL_THUMBNAIL_STATE, onThumbnailError, onThumbnailLoad, youtubeThumbnailCandidates } from '../../lib/youtubeThumbnail'
import { PlacePhotoCredit } from '../PlacePhotoHeader'

const YT_ID = /^[A-Za-z0-9_-]{11}$/
export const FROM_RECORDING = 'From the meeting’s recording'

export interface RecordPicture {
  image: ReactNode
  credit: ReactNode
}

export function useRecordPicture(videoId: string | null | undefined, placeId: string | null | undefined): RecordPicture {
  const [still, setStill] = useState(INITIAL_THUMBNAIL_STATE)
  const [lost, setLost] = useState<string | null>(null)
  const src = videoId && YT_ID.test(videoId) ? youtubeThumbnailCandidates(videoId)[still.idx] : undefined
  const { data } = useQuery({
    queryKey: ['place-photo', placeId],
    queryFn: () => fetchPlacePhoto(placeId as string),
    // Asked for only when the recording has no picture.
    enabled: !src && Boolean(placeId),
    staleTime: 60 * 60 * 1000,
    retry: false,
  })
  if (src) {
    return {
      image: (
        <img
          key={src}
          src={src}
          alt=""
          // The two smaller stills are 4:3 with black bars above and below: enlarged by a third, the bars are out of view.
          className={`absolute inset-0 h-full w-full object-cover ${still.idx > 0 ? 'scale-[1.34]' : ''}`}
          data-testid="record-picture"
          onLoad={(e) => {
            const { naturalWidth } = e.currentTarget
            setStill((s) => onThumbnailLoad(s, { naturalWidth }))
          }}
          onError={() => setStill(onThumbnailError)}
        />
      ),
      credit: FROM_RECORDING,
    }
  }
  const photo = data?.photo && data.photo.image_url !== lost ? data.photo : null
  if (!photo) return { image: null, credit: null }
  return {
    image: (
      <img
        src={photo.image_url}
        alt=""
        className="absolute inset-0 h-full w-full object-cover"
        data-testid="record-picture"
        onError={() => setLost(photo.image_url)}
      />
    ),
    credit: <PlacePhotoCredit photo={photo} />,
  }
}
