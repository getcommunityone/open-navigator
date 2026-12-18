// "Around [nickname]" under a place's name (#4212): only a nickname a person approved, from Wikidata, linked to it.
export default function NicknameLine({ nickname, sourceUrl, className = '' }: { nickname?: string | null; sourceUrl?: string | null; className?: string }) {
  if (!nickname) return null
  return (
    <p className={className} data-testid="place-nickname">
      Around{' '}
      {sourceUrl ? (
        <a href={sourceUrl} target="_blank" rel="noopener noreferrer" title="Where this nickname comes from: Wikidata" className="underline-offset-2 hover:underline">
          {nickname}
        </a>
      ) : (
        nickname
      )}
    </p>
  )
}
