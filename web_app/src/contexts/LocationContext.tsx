import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react'
import { useAuth } from './AuthContext'
import { stateNameToCode } from '../utils/stateMapping'
import { savedPlace } from './savedPlace'

export type LocationGranularity = 'state' | 'county'

export interface LocationData {
  address?: string
  state: string
  county: string
  city: string
  /** When Nominatim returns a state or county boundary without a city/town. */
  granularity?: LocationGranularity
  school_board?: string
  /** The place's own record, when we know it: 3,710 town names repeat within their state (#2927). */
  jurisdiction_id?: string
  latitude?: number
  longitude?: number
}

interface LocationContextType {
  location: LocationData | null
  setLocation: (location: LocationData) => void
  clearLocation: () => void
  hasLocation: boolean
}

const LocationContext = createContext<LocationContextType | undefined>(undefined)

/** The place an earlier visit saved, read before the first paint so home opens on the reader's town (#4138). */
function earlierPlace(): LocationData | null {
  try {
    const saved = localStorage.getItem('user_location')
    if (!saved) return null
    const place = savedPlace(JSON.parse(saved) as LocationData)
    return { ...place, state: place.state ? stateNameToCode(place.state) : place.state }
  } catch {
    return null
  }
}

export const LocationProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const { user, isAuthenticated, isLoading: authLoading } = useAuth()
  const [location, setLocationState] = useState<LocationData | null>(earlierPlace)

  // Prefer the most recent manual selection from localStorage. If there is no
  // manual selection, wait for AuthContext's asynchronous /auth/me request and
  // then hydrate from the signed-in user's profile.
  useEffect(() => {
    const savedLocation = localStorage.getItem('user_location')
    if (savedLocation) {
      try {
        // Drops an address or coordinates an earlier visit saved (#4258); the save below removes them from the browser.
        const parsed = savedPlace(JSON.parse(savedLocation) as LocationData)
        
        // Migrate full state names to state codes
        if (parsed.state) {
          parsed.state = stateNameToCode(parsed.state)
        }
        
        setLocationState(parsed)
        
        // Save back the migrated version
        localStorage.setItem('user_location', JSON.stringify(parsed))
        return // A manual selection takes precedence over the profile.
      } catch (e) {
        console.error('Failed to parse saved location:', e)
        // A corrupt value must not permanently block the profile fallback.
        localStorage.removeItem('user_location')
      }
    }
    
    if (authLoading) return

    if (isAuthenticated && user && user.state && user.city) {
      const stateCode = stateNameToCode(user.state)
      
      const profileLocation = {
        state: stateCode,
        county: user.county || '',
        city: user.city,
        school_board: user.school_board,
      }
      
      setLocationState(profileLocation)
    }
  }, [authLoading, isAuthenticated, user])

  const setLocation = (picked: LocationData) => {
    const newLocation = savedPlace(picked)
    setLocationState(newLocation)
    
    // Always save to localStorage (even for authenticated users as a backup)
    localStorage.setItem('user_location', JSON.stringify(newLocation))
  }

  const clearLocation = () => {
    setLocationState(null)
    localStorage.removeItem('user_location')
  }

  const hasLocation =
    location !== null &&
    !!location.state &&
    (!!location.city ||
      location.granularity === 'state' ||
      (location.granularity === 'county' && !!location.county))

  return (
    <LocationContext.Provider value={{ location, setLocation, clearLocation, hasLocation }}>
      {children}
    </LocationContext.Provider>
  )
}

export const useLocation = () => {
  const context = useContext(LocationContext)
  if (context === undefined) {
    throw new Error('useLocation must be used within a LocationProvider')
  }
  return context
}

/** The state of the reader's saved town, or null with none saved (or outside the provider). */
export const useSavedState = (): string | null => useContext(LocationContext)?.location?.state || null

/** The reader's saved place, or null with none saved (or outside the provider) (#4562). */
export const useSavedLocation = (): LocationData | null => useContext(LocationContext)?.location ?? null
