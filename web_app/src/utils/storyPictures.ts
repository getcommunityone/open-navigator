// Which picture goes with a story (#4347, #4369). The pictures are in web_app/public/story-photos: <name>.webp and
// <name>-400.webp for each name below. They are made with AI and never show a real place, and the page says so.
// How it works, and how to add one: web_docs/docs/development/story-pictures.md
import type { EditionLine } from '../api/editions'

export const STORY_PICTURES = [
  'airports', 'animals', 'arts', 'bars-and-restaurants', 'bike-lanes', 'budget-and-taxes', 'buses', 'chickens', 'city-hall',
  'construction', 'data-centers', 'events', 'fire-and-ambulance', 'gas-stations', 'health-care', 'housing', 'laws', 'libraries',
  'nature', 'parking', 'parks', 'public-meeting', 'public-safety', 'recycling-and-trash', 'roundabouts', 'schools', 'shelters',
  'shops-and-business', 'solar-and-energy', 'sports-fields', 'street-cameras', 'streets-and-traffic', 'swimming-pools',
  'water-and-sewer', 'zoning-and-land-use',
] as const

export type StoryPictureName = (typeof STORY_PICTURES)[number]

/** Every curated topic (`query_id` in dbt_project/seeds/curated_topics.csv). Close topics share a picture. */
export const TOPIC_PICTURES: Record<string, StoryPictureName> = {
  'access-to-health-care': 'health-care',
  'affordable-housing': 'housing',
  'airport-operations': 'airports',
  'alcohol-licensing': 'bars-and-restaurants',
  'animal-shelters': 'animals',
  annexation: 'zoning-and-land-use',
  'artificial-turf': 'sports-fields',
  'backyard-chickens': 'chickens',
  'battery-storage': 'solar-and-energy',
  'bike-lanes': 'bike-lanes',
  budget: 'budget-and-taxes',
  'building-setbacks': 'zoning-and-land-use',
  'business-licensing': 'shops-and-business',
  'cannabis-regulation': 'shops-and-business',
  'children-youth-childcare': 'schools',
  'climate-sustainability': 'nature',
  'data-centers': 'data-centers',
  'debt-and-bonds': 'budget-and-taxes',
  'development-projects': 'construction',
  'domestic-violence': 'public-safety',
  'downtown-development': 'shops-and-business',
  'drugs-and-overdoses': 'health-care',
  entertainment: 'events',
  'events-and-celebrations': 'events',
  'fencing-issues': 'housing',
  'fire-and-ems': 'fire-and-ambulance',
  'gas-stations': 'gas-stations',
  guns: 'public-safety',
  'homeless-encampments': 'shelters',
  'homelessness-and-shelters': 'shelters',
  'immigration-and-sanctuary': 'city-hall',
  'jobs-and-workforce': 'shops-and-business',
  'land-use': 'zoning-and-land-use',
  'license-plate-readers': 'street-cameras',
  'local-taxation': 'budget-and-taxes',
  'missing-middle-housing': 'housing',
  'opioid-settlement': 'health-care',
  parking: 'parking',
  'parks-funding': 'parks',
  pickleball: 'sports-fields',
  'police-staffing': 'public-safety',
  'public-art': 'arts',
  'public-libraries': 'libraries',
  'public-transit': 'buses',
  'road-diets': 'streets-and-traffic',
  roundabouts: 'roundabouts',
  'salary-and-compensation': 'budget-and-taxes',
  'school-safety': 'schools',
  'short-term-rentals': 'housing',
  'sidewalk-infrastructure': 'streets-and-traffic',
  'signage-regulations': 'shops-and-business',
  'solar-farms': 'solar-and-energy',
  'speed-bumps': 'streets-and-traffic',
  'speed-cameras': 'street-cameras',
  'sports-facilities': 'sports-fields',
  'street-lighting': 'streets-and-traffic',
  'swimming-pools': 'swimming-pools',
  'tenant-issues': 'housing',
  'theft-and-break-ins': 'public-safety',
  'traffic-safety': 'streets-and-traffic',
  'tree-management': 'nature',
  viral: 'public-meeting',
  'violent-crime': 'public-safety',
  'waste-management': 'recycling-and-trash',
  'water-fluoridation': 'water-and-sewer',
  'water-sewer-stormwater': 'water-and-sewer',
  'youth-crime': 'public-safety',
  'zoning-regulations': 'zoning-and-land-use',
}

const words = (list: string) => new RegExp(`\\b(?:${list})\\b`, 'i')

/**
 * Names that hold a picture word but aren't about it: "709 High Street", "University Boulevard", "an industrial park",
 * "a hot dog stand", "investment pools". Taken out of the title before the rules below read it.
 */
const NAMES = [
  /\b(?:\d[\w-]*|[A-Z][\w’'.]*)\s+(?:Street|St|Road|Rd|Avenue|Ave|Boulevard|Blvd|Drive|Dr|Lane|Ln|Court|Ct|Place|Parkway|Pkwy|Highway|Hwy|Trail|Circle|Way)\b\.?/g,
  /\b(?:industrial|business|office|technology|research|corporate|mobile home|trailer|rv|trampoline) parks?\b/gi,
  /\bpark[- ]and[- ]ride\b/gi,
  /\bhot dogs?\b/gi,
  /\b(?:investment|insurance|risk|applicant|candidate) pools?\b/gi,
]

/** Words in a decision's own title, most specific first. Only the title: a summary mentions things the story isn't about. */
const TITLE_RULES: [RegExp, StoryPictureName][] = [
  [words('immigra(?:tion|nts?)'), 'city-hall'],
  [words('trafficking'), 'public-safety'],
  [words('demolitions?|demolish(?:ed|ing)?|nuisance abatement|property maintenance'), 'construction'],
  [words('data cent(?:er|re)s?'), 'data-centers'],
  [words('chickens?|hens?|poultry|roosters?'), 'chickens'],
  [words('roundabouts?|traffic circles?'), 'roundabouts'],
  [words('license plate readers?|alprs?|flock|(?:speed|red[- ]light|traffic|surveillance|security) cameras?'), 'street-cameras'],
  [words('gas stations?|fuel(?:ing)? (?:station|pump)s?|travel centers?'), 'gas-stations'],
  [words('pools?|splash pads?|aquatics?(?: centers?)?|natatorium'), 'swimming-pools'],
  [words('pickleball|ball ?fields?|athletic fields?|soccer|baseball|softball|sports|stadium|turf|tennis|golf (?:course|club)s?|arena|gymnasium'), 'sports-fields'],
  [words('solar|wind (?:farm|turbine|energy)s?|battery (?:energy )?storage|electric(?:ity)?(?: rates?| utility| franchise)?|substations?|transmission lines?'), 'solar-and-energy'],
  [words('airports?|runways?|hangars?|aviation'), 'airports'],
  [words('librar(?:y|ies)'), 'libraries'],
  [words('animals?|dogs?|cats?|kennels?|pets?|livestock'), 'animals'],
  [words('bars?|brewer(?:y|ies)|brewing|restaurants?|liquor|alcohol(?:ic)?|beer|wine|taverns?|taprooms?|on[- ]premises?|off[- ]premises?'), 'bars-and-restaurants'],
  [words('bike|bikes|bicycles?|bikeways?|cycling'), 'bike-lanes'],
  [words('bus|buses|transit|paratransit'), 'buses'],
  [words('parking'), 'parking'],
  [words('homeless(?:ness)?|encampments?|emergency shelters?|warming centers?'), 'shelters'],
  [words('fire(?:fighters?| department| station| truck| engine| apparatus| chief| protection)|ambulances?|ems|paramedics?'), 'fire-and-ambulance'],
  [words('police|sheriff(?:’s|\'s)?|law enforcement|jails?|firearms?|guns?|body[- ]worn cameras?'), 'public-safety'],
  [words('trash|garbage|recycling|solid waste|landfill|refuse|compost(?:ing)?'), 'recycling-and-trash'],
  [words('sewers?|wastewater|stormwater|storm drains?|water (?:main|line|rate|tank|tower|system|treatment|utility|supply|meter|service|plant|quality)s?|drainage|hydrants?|fluorid(?:e|ation)'), 'water-and-sewer'],
  [words('murals?|public art|sculptures?|theat(?:er|re)|museums?|art (?:center|installation|commission)'), 'arts'],
  [words('festivals?|parades?|special events?|street fair|farmers[’\']? markets?|concerts?|fireworks|carnival'), 'events'],
  [words('schools?|students?|teachers?|classrooms?|child ?care|day ?care|preschool|superintendent|curriculum'), 'schools'],
  [words('opioids?|naloxone|hospitals?|clinics?|health (?:care|center|clinic|department)|medical|mental health|behavioral health'), 'health-care'],
  [words('parks?|playgrounds?|trails?|greenways?'), 'parks'],
  [words('trees?|wetlands?|conservation|tree canopy|forestry|open space|watershed'), 'nature'],
  [words('sidewalks?|crosswalks?|streets?(?:cape)?|roads?|(?:re)?paving|resurfacing|repaved?|potholes?|traffic|bridges?|intersections?|motor vehicles?|vehicle types?|speed (?:limit|hump|bump|table)s?|highways?|street ?lights?'), 'streets-and-traffic'],
  [words('affordable housing|housing|apartments?|duplex(?:es)?|townhomes?|townhouses?|short[- ]term rentals?|accessory dwelling(?: unit)?s?|adus?|rental|dwellings?|tenants?'), 'housing'],
  [words('budget|tax|taxes|taxation|millage|levy|bonds?|audit|appropriations?|salary|salaries|pay raise|cost[- ]of[- ]living'), 'budget-and-taxes'],
  [words('community development|economic development'), 'shops-and-business'],
  [words('rezon(?:e|ing)|zoning|subdivision|plat|variance|setbacks?|annex(?:ation)?|land use|easements?|site plan|special exception|conditional use'), 'zoning-and-land-use'],
  [words('proclamations?|proclaim(?:s|ed)?|appoint(?:s|ed|ments?)?|reappoint(?:s|ed|ments?)?|elections?|trustees?|minutes'), 'city-hall'],
]

/** Words in the broad subject our reading gave the decision (`EditionLine.subject`), for a title that names nothing above. */
const SUBJECT_RULES: [RegExp, StoryPictureName][] = [
  [/alcohol/i, 'bars-and-restaurants'],
  [/animal/i, 'animals'],
  [/signage/i, 'shops-and-business'],
  [/zoning|land use|planning|annex|subdivision/i, 'zoning-and-land-use'],
  [/housing|residential|real (?:estate|property)/i, 'housing'],
  [/public safety|emergency|police|justice|disaster|public order/i, 'public-safety'],
  [/waste(?! ?water)/i, 'recycling-and-trash'],
  [/utilit|water|sewer|flood/i, 'water-and-sewer'],
  [/energy/i, 'solar-and-energy'],
  [/transport|mobility|traffic/i, 'streets-and-traffic'],
  [/recreation|parks|sport|leisure/i, 'parks'],
  [/school|education|student|youth|child/i, 'schools'],
  [/health|social services|human services|welfare/i, 'health-care'],
  [/environment|climate|conservation|sustainab|coastal|agricult/i, 'nature'],
  [/\barts?\b|culture|cultural|histor|heritage/i, 'arts'],
  [/event|celebration|tourism/i, 'events'],
  [/budget|financ|fiscal|tax|procurement|pension/i, 'budget-and-taxes'],
  [/business|economic|commercial|workforce|licens|community development/i, 'shops-and-business'],
  [/infrastructure|public works|facilit|construction|building|capital|development/i, 'construction'],
  [/legal|legislat|regulat|civil rights|human rights|enforcement|compliance/i, 'laws'],
]

/** A topic's picture. One of the older themes, which have no picture of their own, goes by its name. */
export const topicPicture = (t: { query_id?: string | null; name: string }): StoryPictureName =>
  TOPIC_PICTURES[t.query_id ?? ''] ?? storyPicture({ title: t.name, source_kind: 'decision', subject: t.name })

/**
 * A question's picture, by the same rules as a decision's. It reads the question's own words rather than its topic, because
 * most questions have no curated topic. Themes come as "public_safety" or "Public Safety and Emergency Services".
 */
export const questionPicture = (q: { canonical_text?: string | null; primary_theme?: string | null }): StoryPictureName =>
  storyPicture({ title: q.canonical_text ?? '', source_kind: 'decision', subject: (q.primary_theme ?? '').replace(/_/g, ' ') })

const PICTURE_NEIGHBORS: Partial<Record<StoryPictureName, readonly StoryPictureName[]>> = {
  'public-meeting': ['city-hall', 'laws', 'budget-and-taxes', 'zoning-and-land-use', 'community-center' as StoryPictureName].filter(
    (n): n is StoryPictureName => (STORY_PICTURES as readonly string[]).includes(n),
  ),
  'public-safety': ['fire-and-ambulance', 'street-cameras', 'city-hall', 'laws', 'streets-and-traffic'],
  'city-hall': ['laws', 'budget-and-taxes', 'public-meeting', 'zoning-and-land-use', 'shops-and-business'],
  housing: ['construction', 'zoning-and-land-use', 'streets-and-traffic', 'city-hall', 'parks'],
  'streets-and-traffic': ['bike-lanes', 'roundabouts', 'buses', 'parking', 'construction'],
  'budget-and-taxes': ['city-hall', 'shops-and-business', 'construction', 'laws', 'schools'],
  'zoning-and-land-use': ['construction', 'housing', 'city-hall', 'parks', 'streets-and-traffic'],
  'shops-and-business': ['construction', 'bars-and-restaurants', 'events', 'city-hall', 'budget-and-taxes'],
  schools: ['libraries', 'sports-fields', 'buses', 'parks', 'city-hall'],
  events: ['arts', 'parks', 'shops-and-business', 'city-hall', 'sports-fields'],
}

/** Pick `primary` if unused, else the first unused related picture, else the first unused picture overall (#5346). */
export function pickDistinctPicture(primary: StoryPictureName, used: ReadonlySet<StoryPictureName>): StoryPictureName {
  if (!used.has(primary)) return primary
  for (const alt of PICTURE_NEIGHBORS[primary] ?? []) {
    if (!used.has(alt)) return alt
  }
  for (const candidate of STORY_PICTURES) {
    if (!used.has(candidate)) return candidate
  }
  return primary
}

/** Keep the first card's primary picture and choose distinct neighbors for any duplicates in the same row (#5346). */
export function distinctStoryPictures(primaries: readonly StoryPictureName[]): StoryPictureName[] {
  const used = new Set<StoryPictureName>()
  return primaries.map((primary) => {
    const picked = pickDistinctPicture(primary, used)
    used.add(picked)
    return picked
  })
}

/** A story's picture: its title's own words first, then its broad subject, then city hall (decision) or public meeting. */
export function storyPicture(line: Pick<EditionLine, 'title' | 'source_kind' | 'subject'>): StoryPictureName {
  const title = NAMES.reduce((t, name) => t.replace(name, ' '), line.title ?? '')
  for (const [pattern, name] of TITLE_RULES) if (pattern.test(title)) return name
  for (const [pattern, name] of SUBJECT_RULES) if (pattern.test(line.subject ?? '')) return name
  return line.source_kind === 'decision' ? 'city-hall' : 'public-meeting'
}
