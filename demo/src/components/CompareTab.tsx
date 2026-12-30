import { Fragment, useState } from 'react'
import { FiCheck, FiX } from 'react-icons/fi'
import { dollars, seconds, targetName, typeName, useData, type Dataset, type SystemId } from '../data'
import IssueDetail from './IssueDetail'
import Name from './Name'
import Prose from './Prose'

const SYSTEMS: { id: SystemId; name: string; about: string }[] = [
  { id: 'single_llm', name: 'Single call', about: 'One prompt with all the data and all the rules.' },
  { id: 'workflow', name: 'Workflow', about: 'Code for the exact checks, parallel LLM workers for the rest.' },
]

export default function CompareTab({ id }: { id: string }) {
  const { data, failed } = useData<Dataset>(id)
  const [open, setOpen] = useState<number | null>(null)
  if (failed) return <p className="note">This recording could not be loaded.</p>
  if (!data) return null
  const { systems, planted } = data.compare

  return (
    <>
      <section className="section">
        <h2 className="section-label">Same data, same model</h2>
        <div className="versus">
          {SYSTEMS.map((s) => {
            const r = systems[s.id]
            return (
              <article key={s.id} className={s.id === 'workflow' ? 'panel panel-main' : 'panel'}>
                <h3 className="card-title">{s.name}</h3>
                <p className="card-desc">{s.about}</p>
                <p className="big">{r.found}<span> of {planted.length} errors found</span></p>
                <dl className="stats">
                  <div><dt>Missed</dt><dd>{planted.length - r.found}</dd></div>
                  <div><dt>Wrongly flagged</dt><dd>{r.wrong.length}</dd></div>
                  <div><dt>Time</dt><dd>{seconds(r.seconds)}</dd></div>
                  <div><dt>Cost</dt><dd>{dollars(r.cost)}</dd></div>
                </dl>
              </article>
            )
          })}
        </div>
        <p className="note">
          The first complete run of each. Time depends on how busy the API was: over many runs the workflow is usually
          slower, as the Benchmark tab shows.
        </p>
      </section>

      <section className="section">
        <h2 className="section-label">Answer key</h2>
        <p className="note">Every planted error, and who found it. Select one to see the data.</p>
        <div className="table-wrap">
          <table className="answers">
            <thead>
              <tr>
                <th scope="col">Planted error</th>
                {SYSTEMS.map((s) => <th key={s.id} scope="col">{s.name}</th>)}
              </tr>
            </thead>
            <tbody>
              {planted.map((p, n) => (
                <Fragment key={n}>
                  <tr>
                    <th scope="row">
                      <button className="row-button" aria-expanded={open === n} onClick={() => setOpen(open === n ? null : n)}>
                        <Name text={targetName(p)} />
                        <span className="issue-type">{typeName(p.type)}</span>
                      </button>
                    </th>
                    {SYSTEMS.map((s) => <td key={s.id}><Mark found={p.foundBy.includes(s.id)} /></td>)}
                  </tr>
                  {open === n && (
                    <tr>
                      <td colSpan={3} className="answer-detail">
                        <p><strong>How it was planted:</strong> {p.note}</p>
                        <IssueDetail target={p} data={data} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="section">
        <h2 className="section-label">Wrongly flagged</h2>
        <div className="versus">
          {SYSTEMS.map((s) => (
            <div key={s.id}>
              <h3 className="mini-label">{s.name}</h3>
              {systems[s.id].wrong.length === 0 && <p className="note">Nothing.</p>}
              <ul className="dropped">
                {systems[s.id].wrong.map((w) => (
                  <li key={w.type + targetName(w)}>
                    <Name text={targetName(w)} /> <span className="issue-type">{typeName(w.type)}</span>
                    <br /><Prose text={w.evidence} />
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>
    </>
  )
}

function Mark({ found }: { found: boolean }) {
  return found
    ? <span className="mark found"><FiCheck aria-hidden /> Found</span>
    : <span className="mark missed"><FiX aria-hidden /> Missed</span>
}
