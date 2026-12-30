// ---------------------------------------------------------------------------
// Voices in the room (human_element) — puts faces to the testimony.
//
// The AI `person_id`/`speaker_id` are descriptive slugs
// (e.g. "chuck_tracy_resident_baldwin_01003"), NOT MDM person ids, so no
// contact photo joins. We derive a display name + role + a deterministic
// initials avatar from the slug following the same privacy rules as
// `api/routes/decision_people.py` and the Corrections page promise:
//
// - Officials (slug carries a public-office title) keep their full name.
// - Minors / students are never named.
// - Honorific + surname without an official title is never named.
// - Everyone else (residents, citizens, applicants, unknown role) is shown as
//   "First L." (first name and last initial only) when both a first and last
//   name are present, or by role / "Speaker" otherwise.
//
// Single source of truth: shared by DecisionDetail's "Voices in the room"
// section, StoryCard's compact "Voices" attribution row, and UnifiedSearch.
// ---------------------------------------------------------------------------
export const AVATAR_COLORS = [
  { bg: '#e7f2ef', fg: '#1d6b5f' },
  { bg: '#fdeee7', fg: '#c0432a' },
  { bg: '#eaf1f8', fg: '#2f6fb0' },
  { bg: '#efebfb', fg: '#5a4bc0' },
  { bg: '#fbf3e2', fg: '#7a5410' },
  { bg: '#fdeef5', fg: '#b03a78' },
]

export const ROLE_WORDS = new Set([
  'resident', 'residents', 'applicant', 'representative', 'rep', 'owner', 'official', 'officials',
  'council', 'councilmember', 'councilman', 'councilwoman', 'councilor', 'councillor', 'member',
  'mayor', 'attorney', 'director', 'chair', 'chairman', 'chairwoman', 'chairperson', 'president',
  'vice', 'spokesperson', 'staff', 'citizen', 'speaker', 'public', 'commissioner', 'commission',
  'developer', 'petitioner', 'neighbor', 'business', 'manager', 'planner', 'engineer', 'consultant',
  'pastor', 'professor', 'teacher', 'student', 'parent', 'advocate', 'opponent', 'supporter',
  'clerk', 'administrator', 'superintendent', 'sheriff', 'trustee', 'board', 'deputy', 'assistant',
  'alderman', 'alderwoman', 'alderperson', 'supervisor', 'selectman', 'selectwoman', 'chief',
  'alder', 'councilperson', 'selectperson', 'selectmen', 'selectboard', 'select', 'assemblyman', 'assemblywoman',
  'assemblymember', 'senator', 'judge', 'officer', 'police', 'fire', 'unknown', 'unidentified', 'person', 'role',
])

const MINOR_TOKENS = new Set([
  'student', 'students', 'minor', 'child', 'children', 'kid', 'kids', 'youth', 'teen', 'teenager',
  'juvenile', 'pupil',
])

const HONORIFICS = new Set(['mr', 'mrs', 'ms', 'miss', 'dr', 'rev', 'reverend', 'sir'])

const SUFFIXES = new Set(['sr', 'jr', 'ii', 'iii', 'iv'])

const OFFICIAL_SINGLE_TITLES = new Set([
  'mayor', 'councilmember', 'councilman', 'councilwoman', 'councilor', 'councillor',
  'alderman', 'alderwoman', 'alderperson', 'commissioner', 'supervisor', 'selectman',
  'selectwoman', 'trustee', 'chair', 'chairman', 'chairwoman', 'chairperson',
  'chief', 'sheriff', 'superintendent', 'director', 'staff', 'police', 'officer', 'judge',
  'alder', 'councilperson', 'selectperson', 'selectmen', 'selectboard', 'assemblyman', 'assemblywoman', 'assemblymember',
  'senator',
])

const OFFICIAL_PHRASES: readonly (readonly string[])[] = [
  ['mayor', 'pro', 'tem'],
  ['mayor', 'pro', 'tim'],
  ['vice', 'mayor'],
  ['deputy', 'mayor'],
  ['city', 'council', 'member'],
  ['council', 'member'],
  ['council', 'president'],
  ['county', 'commissioner'],
  ['select', 'member'],
  ['selectboard', 'member'],
  ['select', 'board', 'member'],
  ['select', 'board'],
  ['vice', 'chair'],
  ['city', 'manager'],
  ['town', 'manager'],
  ['county', 'manager'],
  ['city', 'administrator'],
  ['town', 'administrator'],
  ['county', 'administrator'],
  ['city', 'attorney'],
  ['county', 'attorney'],
  ['town', 'attorney'],
  ['city', 'clerk'],
  ['town', 'clerk'],
  ['county', 'clerk'],
  ['city', 'engineer'],
  ['police', 'chief'],
  ['fire', 'chief'],
]

export interface Speaker {
  name: string
  role: string
  initials: string
  color: { bg: string; fg: string }
}

const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1).toLowerCase()

function matchOfficialPhraseAt(lowerToks: string[], index: number): readonly string[] | null {
  for (const phrase of OFFICIAL_PHRASES) {
    if (index + phrase.length <= lowerToks.length && phrase.every((word, j) => lowerToks[index + j] === word)) {
      return phrase
    }
  }
  return null
}

function hasOfficialPhrase(lowerToks: string[]): boolean {
  for (let i = 0; i < lowerToks.length; i++) {
    if (matchOfficialPhraseAt(lowerToks, i)) return true
  }
  return false
}

function colorFor(label: string): { bg: string; fg: string } {
  let h = 0
  for (let i = 0; i < label.length; i++) h = (h * 31 + label.charCodeAt(i)) >>> 0
  return AVATAR_COLORS[h % AVATAR_COLORS.length]
}

export function parseSpeaker(id: string): Speaker {
  const toks = (id || '').split('_').filter(Boolean)
  while (toks.length && /^\d+$/.test(toks[toks.length - 1])) toks.pop() // drop trailing FIPS
  const lowerToks = toks.map((t) => t.toLowerCase())

  // Never name minors or students.
  if (lowerToks.some((t) => MINOR_TOKENS.has(t))) {
    return { name: 'Speaker', role: '', initials: '?', color: colorFor('Speaker') }
  }

  const isOfficial =
    lowerToks.some((t) => OFFICIAL_SINGLE_TITLES.has(t)) || hasOfficialPhrase(lowerToks)

  // Drop leading honorific / title when extracting the person's name tokens.
  let start = 0
  let lead: string | null = null
  if (lowerToks.length && (HONORIFICS.has(lowerToks[0]) || OFFICIAL_SINGLE_TITLES.has(lowerToks[0]))) {
    lead = lowerToks[0]
    start = 1
  }

  // Name tokens precede the first official phrase or role/noise token (never include role words like "resident" in a name).
  const rawNameToks: string[] = []
  let roleStart = lowerToks.length
  let matchedPhrase: readonly string[] | null = null
  for (let i = start; i < lowerToks.length; i++) {
    const phrase = matchOfficialPhraseAt(lowerToks, i)
    if (phrase) {
      roleStart = i
      matchedPhrase = phrase
      break
    }
    if (ROLE_WORDS.has(lowerToks[i])) {
      roleStart = i
      break
    }
    rawNameToks.push(lowerToks[i])
  }
  const nameToks = rawNameToks.filter((t) => !SUFFIXES.has(t) && !/^\d+$/.test(t))

  const roleToks = matchedPhrase
    ? [...matchedPhrase]
    : [
        ...new Set(
          lowerToks
            .slice(roleStart)
            .filter((t) => ROLE_WORDS.has(t) && t !== 'unknown' && t !== 'unidentified' && t !== 'person' && t !== 'role'),
        ),
      ]
  if (lead && OFFICIAL_SINGLE_TITLES.has(lead) && !roleToks.includes(lead)) {
    roleToks.unshift(lead)
  }
  const role = roleToks.map(cap).join(' ')

  if (isOfficial) {
    // With a role boundary keep up to 3 tokens ("john_q_smith_councilor"); without one cap at 2 to drop trailing place.
    const displayToks = roleStart < lowerToks.length ? nameToks.slice(0, 3) : nameToks.slice(0, 2)
    const name = displayToks.map(cap).join(' ') || role || 'Official'
    const initials = displayToks.map((t) => t.charAt(0).toUpperCase()).join('').slice(0, 2) || (name.charAt(0).toUpperCase() || '?')
    return { name, role: name === role ? '' : role, initials, color: colorFor(name) }
  }

  // Honorific + surname without an official title: do not show a surname.
  if (lead && HONORIFICS.has(lead)) {
    const fallback = role || 'Speaker'
    return { name: fallback, role: '', initials: fallback.charAt(0).toUpperCase(), color: colorFor(fallback) }
  }

  // Private residents and everyone else: "First L." only when first + last are on record.
  if (nameToks.length >= 2) {
    const first = cap(nameToks[0])
    // With a role boundary, the last name is the final token before it ("john_q_smith_resident" -> "John S.").
    // Without one, trailing tokens are usually the place ("kyle_dotson_tuscaloosa" -> "Kyle D.").
    const lastTok = roleStart < lowerToks.length ? nameToks[nameToks.length - 1] : nameToks[1]
    const lastInit = lastTok.charAt(0).toUpperCase()
    const name = `${first} ${lastInit}.`
    const initials = `${nameToks[0].charAt(0)}${lastInit}`.toUpperCase()
    return { name, role, initials, color: colorFor(name) }
  }

  // Only one name token (e.g. "donna_resident_...") or none: never leak a lone surname or role-as-name.
  const fallback = role || 'Speaker'
  return { name: fallback, role: '', initials: fallback.charAt(0).toUpperCase(), color: colorFor(fallback) }
}
