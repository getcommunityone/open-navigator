import { AddressSearch, LabFrame, TakePart, TopicPills } from './Chrome'
import LabStanceMap from './LabStanceMap'
import { useLabPlace } from './place'
import { MeetingsBlock, StoryCard } from './StoryBlocks'
import { pillById } from './topics'
import { useCivicStories } from './useCivicStories'

export default function SearchConcept() {
  const place = useLabPlace()
  const { stories, stateName } = useCivicStories(place.stateCode, place.city)
  const active = pillById(place.topic)
  const lead = stories.find((story) => story.id === active.id) ?? stories[0]!
  const rest = stories.filter((story) => story.id !== lead.id)
  return (
    <LabFrame concept="search">
      <section className="border-b border-stone-200 bg-white">
        <div className="mx-auto grid max-w-6xl items-end gap-6 px-4 py-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div>
            <p className="font-mono text-xs uppercase tracking-wide text-primary-700">Answers with their sources</p>
            <h1 className="mt-2 font-display text-4xl md:text-5xl">What is being decided where you live?</h1>
            <p className="mt-3 max-w-xl text-lg text-stone-700">
              Search for your town. Each answer is a real count and a passage from the public record.
            </p>
          </div>
          <AddressSearch id="search-address" />
        </div>
        <div className="mx-auto max-w-6xl px-4 pb-6">
          <TopicPills />
        </div>
      </section>
      {stories.some((story) => story.widenNote) && (
        <p className="mx-auto mt-6 max-w-6xl px-4 text-sm font-semibold text-stone-900">
          Some counts are for a wider area than {place.label}. Each card names its own scope.
        </p>
      )}
      <div className="mx-auto mt-8 grid max-w-6xl items-start gap-8 px-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section id="answers" aria-label="Answers" className="space-y-4">
          <StoryCard story={lead} featured />
          {rest.map((story) => (
            <StoryCard key={story.id} story={story} />
          ))}
        </section>
        <MeetingsBlock stateName={stateName} rail />
      </div>
      <TakePart />
      <LabStanceMap concept="search" />
    </LabFrame>
  )
}
