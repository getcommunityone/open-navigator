/**
 * Where CommunityOne may ask for a gift (owner, 2026-12-17, #4339). Many states want a charity to register before it asks
 * their residents for money, so the ask shows only in the states listed here. The plain Donate link in the header and footer
 * is the exception: elsewhere it opens our PayPal Giving Fund page (owner, 2026-12-29, #5572; useGiveHref). Add a state only with the source that says
 * we may ask there, recorded in web_docs/docs/development/nonprofit-law-and-neutrality.md.
 */
export const ASK_STATES: readonly string[] = ['AL', 'IA', 'ID', 'MO', 'NE', 'SD', 'TX']

const code = (s: string | null | undefined) => (s ?? '').trim().toUpperCase()

/**
 * May this page ask? Its state must be listed, and so must the reader's saved town when they have one: a Georgia reader
 * on an Alabama page isn't asked. With no state known, the answer is no.
 */
export function mayAsk(pageState: string | null | undefined, savedState: string | null | undefined): boolean {
  return ASK_STATES.includes(code(pageState)) && (!code(savedState) || ASK_STATES.includes(code(savedState)))
}
