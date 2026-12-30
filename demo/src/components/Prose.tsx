/** Recorded text, with `names` in backticks shown as code. */
export default function Prose({ text }: { text: string }) {
  return text.split('`').map((part, n) => (n % 2 ? <code key={n}>{part}</code> : part))
}
