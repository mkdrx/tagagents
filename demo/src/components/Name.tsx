import { Fragment } from 'react'

/** An event or parameter name that wraps after a dot or a space first, then after an underscore. */
export default function Name({ text }: { text: string }) {
  return (
    <code>
      {text.split(/(?<=\.)|(?<=\/ )/).map((part, n) => (
        <Fragment key={n}>
          {n > 0 && <wbr />}
          <span className="name-part">
            {part.split(/(?<=_)/).map((word, m) => <Fragment key={m}>{m > 0 && <wbr />}{word}</Fragment>)}
          </span>
        </Fragment>
      ))}
    </code>
  )
}
