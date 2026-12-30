import { useEffect, useRef, useState } from 'react'
import { FiChevronDown, FiDownload, FiX } from 'react-icons/fi'
import { useData, type EventSpec, type TrackedEvent } from '../data'
import Name from './Name'

const VIEWS = [
  { id: 'plan', label: 'Tracking plan' },
  { id: 'events', label: 'Events' },
] as const

/** The files that were audited, unchanged. Planted errors are not marked: the Compare tab lists them. */
export default function DataPanel({ id, label, onClose }: { id: string; label: string; onClose: () => void }) {
  const plan = useData<{ events: EventSpec[] }>(`raw/${id}/plan`)
  const events = useData<TrackedEvent[]>(`raw/${id}/events`)
  const [view, setView] = useState<(typeof VIEWS)[number]['id']>('plan')
  const [filter, setFilter] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)

  useEffect(() => dialog.current?.showModal(), [])

  const counts = { plan: plan.data?.events.length, events: events.data?.length }
  const names = new Map<string, number>()
  for (const e of events.data ?? []) names.set(e.event_name, (names.get(e.event_name) ?? 0) + 1)
  const shown = events.data?.filter((e) => !filter || e.event_name === filter)

  return (
    <dialog
      ref={dialog} className="drawer" aria-labelledby="drawer-title" onClose={onClose}
      onClick={(e) => e.target === dialog.current && dialog.current.close()}
    >
      <div className="drawer-inner">
        <header className="drawer-head">
          <div className="drawer-row">
            <h2 id="drawer-title" className="card-title">Shop {label} data</h2>
            <button className="icon-button" aria-label="Close" onClick={() => dialog.current?.close()}>
              <FiX aria-hidden />
            </button>
          </div>
          <div className="drawer-row">
            <div className="picker-group" role="group" aria-label="File">
              {VIEWS.map((v) => (
                <button key={v.id} className="chip" aria-pressed={view === v.id} onClick={() => setView(v.id)}>
                  {v.label}{counts[v.id] !== undefined && ` (${counts[v.id]})`}
                </button>
              ))}
            </div>
            <a className="download" href={`/data/raw/${id}/${view}.json`} download={`${id}-${view}.json`}>
              <FiDownload aria-hidden /> Download JSON
            </a>
          </div>
          {view === 'events' && events.data && (
            <select className="select" aria-label="Filter by event name" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="">All event names</option>
              {[...names].sort(([a], [b]) => a.localeCompare(b)).map(([name, count]) => (
                <option key={name} value={name}>{name} ({count})</option>
              ))}
            </select>
          )}
        </header>
        <div key={view + filter} className="drawer-body">
          {{ plan, events }[view].failed && <p className="note">This file could not be loaded.</p>}
          {view === 'plan' && plan.data?.events.map((spec) => <PlannedEvent key={spec.name} spec={spec} />)}
          {view === 'events' && shown?.map((e) => (
            <details key={e.event_id} className="entry">
              <summary>
                <span className="entry-text">
                  <Name text={e.event_name} />
                  <span className="issue-type">{e.event_id}</span>
                </span>
                <FiChevronDown className="chevron" aria-hidden />
              </summary>
              <pre className="code entry-code" tabIndex={0}>{JSON.stringify(e, null, 2)}</pre>
            </details>
          ))}
        </div>
      </div>
    </dialog>
  )
}

function PlannedEvent({ spec }: { spec: EventSpec }) {
  return (
    <details className="entry">
      <summary>
        <span className="entry-text">
          <Name text={spec.name} />
          <span className="issue-type">{spec.description}</span>
        </span>
        <FiChevronDown className="chevron" aria-hidden />
      </summary>
      <div className="entry-body">
        {spec.required_consent.length > 0 && (
          <p className="note">Needs consent: <code>{spec.required_consent.join(', ')}</code></p>
        )}
        {spec.parameters.length === 0 ? <p className="note">No parameters.</p> : (
          <dl className="rule">
            {spec.parameters.map((p) => (
              <div key={p.name}>
                <dt><Name text={p.name} /></dt>
                <dd>
                  {p.description}
                  <span className="rule-facts">
                    {p.type}, {p.required ? 'required' : 'optional'}
                    {p.allowed_values && <>, one of: {p.allowed_values.join(', ')}</>}
                    {p.required_consent.length > 0 && <>, needs consent: {p.required_consent.join(', ')}</>}
                  </span>
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>
    </details>
  )
}
