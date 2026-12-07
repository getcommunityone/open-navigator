import { describe, expect, it } from 'vitest'
import { assistantSteps, mcpUrl } from './aiAssistant'

describe('add to your AI assistant (#2307)', () => {
  it('is off unless the build names an https MCP address', () => {
    expect(mcpUrl(undefined)).toBeNull()
    expect(mcpUrl('')).toBeNull()
    expect(mcpUrl('http://www.communityone.com/mcp')).toBeNull()
    expect(mcpUrl('javascript:alert(1)')).toBeNull()
    expect(mcpUrl(' https://www.communityone.com/mcp ')).toBe('https://www.communityone.com/mcp')
  })

  it('gives steps for Claude, ChatGPT, Claude Code, Codex and other apps, each with the address to copy', () => {
    const url = 'https://www.communityone.com/mcp'
    const steps = assistantSteps(url)
    expect(steps.map((s) => s.id)).toEqual(['claude', 'chatgpt', 'claude_code', 'codex', 'other'])
    for (const s of steps) expect(s.copy).toContain(url)
    expect(steps.find((s) => s.id === 'claude_code')!.copy).toBe(`claude mcp add --transport http open-navigator ${url}`)
    expect(JSON.parse(steps.find((s) => s.id === 'other')!.copy)).toEqual({ mcpServers: { 'open-navigator': { type: 'http', url } } })
  })
})
