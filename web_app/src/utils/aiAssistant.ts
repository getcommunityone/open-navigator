/**
 * "Add CommunityOne Navigator to your AI assistant" (#2307): the steps to connect an assistant (Claude, ChatGPT and
 * others) to our MCP server (`packages/mcp-server`, #2334), so it can look up a town's meetings, decisions and
 * agendas for the reader.
 *
 * Off until the owner deploys the hosted endpoint: the build sets `VITE_MCP_URL` (an https address) only then. With no
 * address, the action isn't shown, so the site never points readers at an address that doesn't answer.
 */

/** The hosted MCP address from the build setting, or null (the action is hidden). Only https. */
export function mcpUrl(value: string | undefined | null = import.meta.env.VITE_MCP_URL as string | undefined): string | null {
  const v = (value ?? '').trim()
  return /^https:\/\/[^\s"'<>]+$/i.test(v) ? v : null
}

export interface AssistantStep {
  id: 'claude' | 'chatgpt' | 'claude_code' | 'codex' | 'other'
  /** The app, in words. */
  app: string
  /** Where to paste it. */
  how: string
  /** What to copy. */
  copy: string
}

/** One entry per kind of app, in the order most readers have them. The server's key stays `open-navigator` (its id). */
export function assistantSteps(url: string): AssistantStep[] {
  return [
    { id: 'claude', app: 'Claude (web, desktop or phone)', how: 'Settings → Connectors → Add custom connector, then paste the address.', copy: url },
    { id: 'chatgpt', app: 'ChatGPT', how: 'Settings → Connectors (developer mode) → Create, then paste the address.', copy: url },
    { id: 'claude_code', app: 'Claude Code', how: 'Run this in a terminal.', copy: `claude mcp add --transport http open-navigator ${url}` },
    { id: 'codex', app: 'Codex', how: 'Run this in a terminal.', copy: `codex mcp add open-navigator --url ${url}` },
    {
      id: 'other',
      app: 'Cursor, VS Code and other apps',
      how: 'Add this to the app’s MCP settings file.',
      copy: JSON.stringify({ mcpServers: { 'open-navigator': { type: 'http', url } } }),
    },
  ]
}
