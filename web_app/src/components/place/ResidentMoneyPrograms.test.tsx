import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { MoneyProgram } from '../../api/moneyPrograms'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { MoneyProgramsList, splitMoneyPrograms } from './ResidentMoneyPrograms'

const base: Omit<MoneyProgram, 'program_key' | 'program_name' | 'category' | 'sections'> = {
  jurisdiction_id: 'atlanta_1304000',
  scope: 'local',
  summary: 'Summary text.',
  eligibility: 'Residents.',
  fees_text: '$150 per year.',
  steps: ['Step 1.'],
  documents: ['Photo ID.'],
  portal_url: 'https://example.gov/portal',
  source_url: 'https://example.gov/source',
  phone: null,
  checked_date: '2026-12-20',
  stale: false,
  notes: null,
  state_code: 'GA',
  state: 'Georgia',
}

const ITEMS: MoneyProgram[] = [
  {
    ...base,
    program_key: 'ebike_rebate',
    program_name: 'Atlanta E-Bike Rebate Program',
    category: 'incentive_or_rebate',
    sections: ['money'],
  },
  {
    ...base,
    program_key: 'short_term_rental_license',
    program_name: 'Atlanta Short-Term Rental License (Airbnb / Vrbo)',
    category: 'short_term_rental',
    sections: ['money'],
  },
  {
    ...base,
    program_key: 'boat_registration',
    program_name: 'Georgia boat registration',
    category: 'boat_license',
    sections: ['money', 'entertainment'],
    scope: 'state',
  },
  {
    ...base,
    program_key: 'gun_permit',
    program_name: 'Georgia Weapons Carry License (WCL)',
    category: 'gun_license',
    sections: ['money', 'entertainment'],
    scope: 'state',
  },
]

describe('ResidentMoneyPrograms', () => {
  it('splits incentives/programs from licenses/fees', () => {
    const { incentives, licenses } = splitMoneyPrograms(ITEMS)
    expect(incentives.map((i) => i.program_key)).toEqual(['ebike_rebate'])
    expect(licenses.map((i) => i.program_key)).toEqual([
      'short_term_rental_license',
      'boat_registration',
      'gun_permit',
    ])
  })

  it('renders both incentives and licenses (STR, boat, gun) on the Money section with the neutral line', () => {
    const html = renderToStaticMarkup(<MoneyProgramsList items={ITEMS} placeName="Atlanta" mode="money" />)
    expect(html).toContain('Tax incentives, deductions and public programs')
    expect(html).toContain('Licenses, permits and fees')
    expect(html).toContain('Atlanta E-Bike Rebate Program')
    expect(html).toContain('Atlanta Short-Term Rental License (Airbnb / Vrbo)')
    expect(html).toContain('Georgia boat registration')
    expect(html).toContain('Georgia Weapons Carry License (WCL)')
    expect(html).toContain(NEUTRAL_LINE)
    expect(html.toLowerCase()).not.toContain('boondoggle')
  })

  it('renders boat and firearm licenses on the Entertainment section with the neutral line', () => {
    const entItems = ITEMS.filter((i) => i.sections.includes('entertainment'))
    const html = renderToStaticMarkup(
      <MoneyProgramsList items={entItems} placeName="Atlanta" mode="entertainment" />,
    )
    expect(html).toContain('Boat and firearm licenses in Atlanta')
    expect(html).toContain('Georgia boat registration')
    expect(html).toContain('Georgia Weapons Carry License (WCL)')
    expect(html).not.toContain('Atlanta E-Bike Rebate Program')
    expect(html).toContain(NEUTRAL_LINE)
  })
})
