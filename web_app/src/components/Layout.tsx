import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import AuthErrorBanner from './AuthErrorBanner'
import LazyRouteBoundary from './LazyRouteBoundary'
import Notice from './Notice'
import SiteFooter from './SiteFooter'
import SiteHeader from './SiteHeader'
import PageClose from './PageClose'
import { showsPageClose } from '../lib/pageClose'
import { PLACE_PICK_STATE } from '../hooks/usePlacePick'
import { useStickyPlace } from '../hooks/useStickyPlace'

export default function Layout() {
  // A place picked in the header rewrites ?state=&city=; most pages read their scope from the URL once, on mount, so the
  // page is remounted after that navigation commits and its label, query and results follow the new place together
  // (#1191, CLAUDE.md). Keyed on the pick marker in history state, so in-page URL changes never remount.
  const routerLocation = useLocation()
  // #2426: Back to a page from before a header pick keeps the picked place.
  useStickyPlace()
  const pickedAt = (routerLocation.state as Record<string, unknown> | null)?.[PLACE_PICK_STATE]
  const lastPick = useRef(pickedAt)
  const [placeKey, setPlaceKey] = useState(0)
  useEffect(() => {
    if (pickedAt == null || pickedAt === lastPick.current) return
    lastPick.current = pickedAt
    setPlaceKey((k) => k + 1)
  }, [pickedAt])

  return (
    <div className="min-h-screen page-bg">
      {/* Shared top navigation — identical to the home page header. */}
      <SiteHeader />

      {/* Main content — full width (global sidebar removed; home page is the nav hub) */}
      <div className="flex w-full min-w-0 min-h-[calc(100dvh-5rem)] flex-col page-bg">
        <AuthErrorBanner />
        <main id="main-content" tabIndex={-1} className="flex min-h-0 flex-1 flex-col focus:outline-none">
          {showsPageClose(routerLocation.pathname) && <PageClose />}
          <LazyRouteBoundary name="this page" resetKey={routerLocation.pathname}>
            <Outlet key={placeKey} />
          </LazyRouteBoundary>
        </main>
        <SiteFooter />
      </div>
      {/* Settings is a panel over the page, with the message inside it. */}
      {!/^\/settings\/*$/.test(routerLocation.pathname) && <Notice />}
    </div>
  )
}
