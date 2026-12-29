// The Topic map's tab icons (#5525), on the card's buttons and on the map's own tabs.
import { Clock, Landmark, Map as MapIcon, Shapes, type LucideIcon } from 'lucide-react'
import type { MapTab } from '../../../utils/reelMap'

export const TAB_ICON: Record<MapTab, LucideIcon> = { map: MapIcon, officials: Landmark, topics: Shapes, timeline: Clock }
