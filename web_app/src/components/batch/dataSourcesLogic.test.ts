import { describe, expect, it } from 'vitest'
import { dumpMonthLabel, formatCount, refreshState, scheduleLabel } from './dataSourcesLogic'

const row = (over = {}) => ({
  key: 'tpc', label: 'TPC', cost_class: 'free', docs_url: '', bronze_tables: ['bronze_jurisdiction_tpc'],
  rows: { bronze_jurisdiction_tpc: 7 }, last_refresh_at: null, last_state: null, running: false, blocked_reason: null, ...over,
})

describe('refreshState', () => {
  it('is disabled with the server reason when blocked', () => {
    expect(refreshState(row({ blocked_reason: 'needs 32 GB free on C:, has 19 GB' })))
      .toEqual({ disabled: true, reason: 'needs 32 GB free on C:, has 19 GB' })
  })
  it('is disabled while running', () => {
    expect(refreshState(row({ running: true }))).toEqual({ disabled: true, reason: 'refresh running' })
  })
  it('is enabled otherwise', () => {
    expect(refreshState(row())).toEqual({ disabled: false, reason: null })
  })
})

describe('formatCount', () => {
  it('renders a missing count as an em dash, never a number', () => {
    expect(formatCount(null)).toBe('—')
    expect(formatCount(1234)).toBe((1234).toLocaleString())
  })
})

describe('dumpMonthLabel', () => {
  it('names the OpenStates dump month, and nothing when it is unknown', () => {
    expect(dumpMonthLabel('2026-12')).toBe('Dump 2026-12')
    expect(dumpMonthLabel(null)).toBeNull()
    expect(dumpMonthLabel(undefined)).toBeNull()
    expect(dumpMonthLabel('openstates')).toBeNull()
  })
})

describe('scheduleLabel', () => {
  it('names the schedule and whether it is on, and nothing without a schedule', () => {
    expect(scheduleLabel('monthly_first', false)).toBe('Monthly on the 1st · off')
    expect(scheduleLabel('monthly_first', true)).toBe('Monthly on the 1st · on')
    expect(scheduleLabel(null, true)).toBeNull()
    expect(scheduleLabel(undefined, undefined)).toBeNull()
  })
})
