import { useEffect, useState } from 'react'

/**
 * A filter's checkbox (#4267). It ticks at once: the address, and the page read from it, follow a moment later, and a box
 * that waits for them looks broken.
 */
export default function TickBox({ checked, onToggle }: { checked: boolean; onToggle: () => void }) {
  const [on, setOn] = useState(checked)
  useEffect(() => setOn(checked), [checked])
  return (
    <input
      type="checkbox"
      checked={on}
      onChange={() => {
        setOn(!on)
        onToggle()
      }}
      className="h-4 w-4 cursor-pointer rounded border-gray-300 text-primary-600 focus:ring-2 focus:ring-primary-500"
    />
  )
}
