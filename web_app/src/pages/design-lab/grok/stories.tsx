import { AddressSearch, LabFrame, TakePart, TopicPills } from './Chrome'
import LabStanceMap from './LabStanceMap'
import { useLabPlace } from './place'
import { MeetingsBlock, NumbersLink, StoryCard } from './StoryBlocks'
import { pillById } from './topics'
import { useCivicStories } from './useCivicStories'

export default function StoriesConcept() {
  const place = useLabPlace()
  const { stories, stateName } = useCivicStories(place.stateCode, place.city)
  const active = pillById(place.topic)
  const lead = stories.find((story) => story.id === active.id) ?? stories[0]!
  const rest = stories.filter((story) => story.id !== lead.id)
  return (
    <LabFrame concept="stories">
      <section className="border-b border-stone-200 bg-white">
        <div className="mx-auto grid max-w-6xl items-end gap-6 px-4 py-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div>
            <p className="font-mono text-xs uppercase tracking-wide text-primary-700">A data story</p>
            <h1 id="lead" className="mt-2 font-display text-4xl md:text-6xl">
              {lead.label} in {place.label === 'National' ? 'the United States' : place.label}
            </h1>
            <p className="mt-3 max-w-xl text-lg text-stone-700">
              One count, and one passage from the public record. The card under this says which place the count is for.
            </p>
          </div>
          <AddressSearch id="story-address" />
        </div>
        <div className="mx-auto max-w-6xl px-4 pb-6">
          <div className="mt-4">
            <TopicPills />
          </div>
        </div>
      </section>
      {stories.some((story) => story.widenNote) && (
        <p className="mx-auto mt-6 max-w-6xl px-4 text-sm font-semibold text-stone-900">
          Some counts are for a wider area than {place.label}. Each card names its own scope.
        </p>
      )}
      <div className="mx-auto mt-8 max-w-6xl px-4">
        <StoryCard story={lead} featured />
      </div>
      <LabStanceMap concept="stories" />
      <section id="stories" aria-labelledby="more-stories" className="mx-auto mt-12 max-w-6xl px-4">
        <h2 id="more-stories" className="font-display text-3xl">
          More from the record
        </h2>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {rest.map((story) => (
            <StoryCard key={story.id} story={story} />
          ))}
        </div>
        <p className="mt-4 text-sm">
          <NumbersLink />
        </p>
      </section>
      <MeetingsBlock stateName={stateName} />
      <TakePart />
    </LabFrame>
  )
}
