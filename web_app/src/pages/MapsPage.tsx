// Maps (`/maps`): the data map, the Data Stories tiles and the other national maps, as home showed them before the feed.
import AuthErrorBanner from '../components/AuthErrorBanner'
import NationalDataStories from '../components/home/NationalDataStories'
import NeutralLineNote from '../components/NeutralLineNote'
import SiteFooter from '../components/SiteFooter'
import SiteHeader from '../components/SiteHeader'

export default function MapsPage() {
  return (
    <div className="min-h-screen bg-[#fafaf9] text-stone-900" style={{ fontFamily: "'Source Sans 3', system-ui, sans-serif" }}>
      <SiteHeader />
      <AuthErrorBanner />
      <main id="main-content" tabIndex={-1} className="focus:outline-none">
        <h1 className="mx-auto max-w-6xl px-4 pt-6 text-3xl font-bold text-stone-900 sm:px-6" style={{ fontFamily: "'Playfair Display', Georgia, serif" }}>
          Maps
        </h1>
        <NationalDataStories />
        <NeutralLineNote className="mx-auto max-w-[60em] px-4 pb-8 text-center text-xs text-[#57534e]" />
      </main>
      <SiteFooter />
    </div>
  )
}
