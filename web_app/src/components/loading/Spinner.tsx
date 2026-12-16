/**
 * The kit's one circular spinner (#3687): a pale ring with a teal arc, on Tailwind's `animate-spin`. It sits beside the slow
 * line, never alone, and stands still under reduced motion. The `!` keeps it round on the story pages, whose style squares
 * every corner. For the eye only: the status region says what is loading.
 */
export default function Spinner({ className = 'h-5 w-5' }: { className?: string }) {
  return (
    <span
      className={`inline-block shrink-0 !rounded-full border-2 border-stone-200 border-t-primary-600 motion-safe:animate-spin ${className}`}
      aria-hidden="true"
      data-loading-spinner=""
    />
  )
}
