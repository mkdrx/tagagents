import type { Dataset, EventSpec, Target, TrackedEvent } from '../data'

const MAX_EVENTS = 2

/** The exact events behind an issue, next to the part of the plan they break. */
export default function IssueDetail({ target, data }: { target: Target; data: Dataset }) {
  const names = [target.event, target.related].filter((n): n is string => !!n)
  const events = target.eventIds.slice(0, MAX_EVENTS).map((id) => data.events[id])
  const hidden = target.eventIds.length - events.length
  return (
    <div className="evidence">
      {events.length > 0 && (
        <div>
          <h4 className="mini-label">What was sent</h4>
          {events.map((e) => <EventCode key={e.event_id} event={e} target={target} />)}
          {hidden > 0 && <p className="note">and {hidden} more with the same problem</p>}
        </div>
      )}
      <div className={events.length ? undefined : 'evidence-wide'}>
        <h4 className="mini-label">What the plan says</h4>
        {names.map((name) => {
          const spec = data.plan.find((s) => s.name === name)
          return spec
            ? <Rule key={name} spec={spec} target={target} />
            : <p key={name} className="rule"><code>{name}</code> is not in the plan.</p>
        })}
      </div>
    </div>
  )
}

function EventCode({ event, target }: { event: TrackedEvent; target: Target }) {
  const consentIssue = target.type === 'consent_violation'
  const spelled = (k: string, v: unknown) => `${k}: ${JSON.stringify(v)}`
  const lines = [
    { text: spelled('event', event.event_name), hot: !target.param && !consentIssue },
    ...Object.entries(event.consent).map(([k, v]) => ({ text: spelled(k, v), hot: consentIssue && v === 'denied' })),
    ...Object.entries(event.params).map(([k, v]) => ({ text: spelled(k, v), hot: k === target.param })),
  ]
  if (target.param && !(target.param in event.params)) {
    lines.push({ text: `${target.param}: (not sent)`, hot: true })
  }
  return (
    <pre className="code" tabIndex={0} aria-label={`Event ${event.event_id}`}>
      <span className="code-line code-id">{event.event_id}</span>
      {lines.map((l) => (
        <span key={l.text} className={l.hot ? 'code-line hot' : 'code-line'}>{l.text}</span>
      ))}
    </pre>
  )
}

function Rule({ spec, target }: { spec: EventSpec; target: Target }) {
  const param = spec.parameters.find((p) => p.name === target.param)
  const consent = param ? param.required_consent : spec.required_consent
  return (
    <dl className="rule">
      <dt><code>{spec.name}</code></dt>
      <dd>{spec.description}</dd>
      {param && (
        <>
          <dt><code>{param.name}</code></dt>
          <dd>
            {param.description}
            <span className="rule-facts">
              {param.type}, {param.required ? 'required' : 'optional'}
              {param.allowed_values && <>, one of: {param.allowed_values.join(', ')}</>}
            </span>
          </dd>
        </>
      )}
      {target.param && !param && (
        <>
          <dt><code>{target.param}</code></dt>
          <dd>Not in the plan. Planned: {spec.parameters.map((p) => p.name).join(', ')}.</dd>
        </>
      )}
      {target.type === 'consent_violation' && (
        <>
          <dt>Consent</dt>
          <dd>Only allowed when <code>{consent.join(', ')}</code> is granted.</dd>
        </>
      )}
    </dl>
  )
}
