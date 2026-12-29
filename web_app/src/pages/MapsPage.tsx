// `/maps`: the data map, the Data Stories tiles and the other national maps, as home showed them before the feed.
// The Maps tab opens the map explorer (#5505), so this page is named for what it holds (#5510). Its address is unchanged.
import AuthErrorBanner from '../components/AuthErrorBanner'
import NationalDataStories from '../components/home/NationalDataStories'
import NeutralLineNote from '../components/NeutralLineNote'
import Notice from '../components/Notice'
import SiteFooter from '../components/SiteFooter'
import SiteHeader from '../components/SiteHeader'

export default function MapsPage() {
  return (
    <div className="min-h-screen bg-[#fafaf9] text-stone-900" style={{ fontFamily: "'Source Sans 3', system-ui, sans-serif" }}>
      <SiteHeader />
      <AuthErrorBanner />
      <main id="main-content" tabIndex={-1} className="focus:outline-none">
        {/* For screen readers and the outline only: the first section's own heading, "Data Stories", is what a reader
            sees, and two headings stacked there said nearly the same thing (#5510). */}
        <h1 className="sr-only">Data stories and more maps</h1>
        <NationalDataStories />
        <NeutralLineNote className="mx-auto max-w-[60em] px-4 pb-8 text-center text-xs text-[#57534e]" />
      </main>
      <SiteFooter />
      <Notice />
    </div>
  )
}
