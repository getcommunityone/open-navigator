import { describe, expect, it } from 'vitest'
import { parseSpeaker } from './speakers'

describe('parseSpeaker privacy rules', () => {
  it('shortens private resident full names to first name and last initial', () => {
    expect(parseSpeaker('rodry_rushing_resident_tuscaloosa_01125')).toMatchObject({
      name: 'Rodry R.',
      role: 'Resident',
      initials: 'RR',
    })
    expect(parseSpeaker('chuck_tracy_resident_baldwin_01003')).toMatchObject({
      name: 'Chuck T.',
      role: 'Resident',
      initials: 'CT',
    })
    expect(parseSpeaker('john_q_smith_resident_tuscaloosa_01125')).toMatchObject({
      name: 'John S.',
      role: 'Resident',
      initials: 'JS',
    })
  })

  it('never turns a role word into a last name', () => {
    expect(parseSpeaker('donna_resident_baldwin_01003')).toMatchObject({
      name: 'Resident',
      role: '',
    })
    expect(parseSpeaker('unknown_unknown_unknown_pickens_13227')).toMatchObject({
      name: 'Speaker',
      role: '',
    })
  })

  it('shortens speakers with no role word instead of assuming official status', () => {
    expect(parseSpeaker('kyle_dotson_tuscaloosa_01125')).toMatchObject({
      name: 'Kyle D.',
      initials: 'KD',
    })
    expect(parseSpeaker('kyle_dotson')).toMatchObject({
      name: 'Kyle D.',
      initials: 'KD',
    })
  })

  it('keeps full names for officials with an office title', () => {
    expect(parseSpeaker('john_faile_councilor_tuscaloosa')).toMatchObject({
      name: 'John Faile',
      role: 'Councilor',
      initials: 'JF',
    })
    expect(parseSpeaker('mayor_walt_maddox_tuscaloosa')).toMatchObject({
      name: 'Walt Maddox',
      role: 'Mayor',
      initials: 'WM',
    })
    expect(parseSpeaker('jane_doe_city_attorney_tuscaloosa')).toMatchObject({
      name: 'Jane Doe',
      role: 'City Attorney',
      initials: 'JD',
    })
  })

  it('knows every elected title the API serves in full (#5610)', () => {
    for (const title of ['alder', 'councilperson', 'selectperson', 'selectmen', 'select_member', 'assemblywoman', 'senator']) {
      expect(parseSpeaker(`dana_kowalski_${title}_madison_5548000`).name, title).toBe('Dana Kowalski')
    }
    expect(parseSpeaker('alder_kowalski_madison_5548000')).toMatchObject({ role: 'Alder' })
  })

  it('never names minors or students', () => {
    expect(parseSpeaker('jake_miller_student_tuscaloosa')).toMatchObject({
      name: 'Speaker',
      role: '',
      initials: '?',
    })
  })

  it('does not leak surnames after honorifics without an official title', () => {
    expect(parseSpeaker('mrs_gonzalez_resident_tuscaloosa')).toMatchObject({
      name: 'Resident',
      role: '',
    })
    expect(parseSpeaker('mr_smith_tuscaloosa')).toMatchObject({
      name: 'Speaker',
      role: '',
    })
  })
})
