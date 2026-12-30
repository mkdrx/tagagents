import { useState } from 'react'
import { FiCheck, FiX } from 'react-icons/fi'
import Prose from './Prose'
import { dollars, percent, seconds, targetName, typeName, type Index, type Summary } from '../data'

const SYSTEMS = [
  { id: 'code_only', name: 'Code only' },
  { id: 'single_llm', name: 'Single call' },
  { id: 'code_plus_llm', name: 'Code + one call' },
  { id: 'workflow_replayed', name: 'Workflow' },
]
const TABLE = [
  ...SYSTEMS,
  { id: 'workflow_with_judge', name: 'Workflow with judge' },
  { id: 'workflow', name: 'Workflow, new runs' },
]

interface Chart {
  title: string
  hint: string
  get: (s: Summary) => number | null
  show: (v: number | null) => string
  max?: number
}
const CHARTS: Chart[] = [
  { title: 'Recall', hint: 'Planted errors that were found. Higher is better.', get: (s) => s.recall, show: percent, max: 1 },
  { title: 'Precision', hint: 'Reported issues that were real. Higher is better.', get: (s) => s.precision, show: percent, max: 1 },
  { title: 'Cost per audit', hint: 'Lower is better.', get: (s) => s.cost, show: dollars },
  { title: 'Median time', hint: 'Lower is better.', get: (s) => s.seconds, show: seconds },
]

export default function BenchmarkTab({ index }: { index: Index }) {
  const [split, setSplit] = useState(index.benchmark[0].id)
  const bench = index.benchmark.find((b) => b.id === split)!

  return (
    <>
      <section className="section">
        <h2 className="section-label">Datasets</h2>
        <div className="picker-group" role="group" aria-label="Datasets">
          {index.benchmark.map((b) => (
            <button key={b.id} className="chip" aria-pressed={b.id === split} onClick={() => setSplit(b.id)}>
              {b.label} ({Object.keys(b.datasets).length} shops)
            </button>
          ))}
        </div>
      </section>

      <section className="section">
        <h2 className="section-label">Results</h2>
        <div className="charts">
          {CHARTS.map((c) => <Bars key={c.title} chart={c} systems={bench.systems} />)}
        </div>
      </section>

      <section className="section">
        <h2 className="section-label">All numbers</h2>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="All numbers">
          <table className="numbers">
            <thead>
              <tr>
                <th scope="col">System</th>
                <th scope="col">Runs</th>
                <th scope="col">Recall</th>
                <th scope="col">Precision</th>
                <th scope="col">Judgment recall</th>
                <th scope="col">Judgment precision</th>
                <th scope="col">Traps hit</th>
                <th scope="col">Cost</th>
                <th scope="col">Time</th>
              </tr>
            </thead>
            <tbody>
              {TABLE.map(({ id, name }) => {
                const s = bench.systems[id]
                return (
                  <tr key={id}>
                    <th scope="row">{name}</th>
                    <td>{s.runs}{s.failedRuns > 0 && <span className="sub">{s.failedRuns} incomplete</span>}</td>
                    <td>{percent(s.recall)}</td>
                    <td>{percent(s.precision)}</td>
                    <td>{percent(s.judgmentRecall)}</td>
                    <td>{percent(s.judgmentPrecision)}</td>
                    <td>{s.trapsHit} of {s.traps}</td>
                    <td>{dollars(s.cost)}</td>
                    <td>{seconds(s.seconds)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <ul className="notes">
          <li>
            <strong>Workflow</strong> applies the current code to worker answers recorded when the workflow still had a
            judge. <strong>Workflow, new runs</strong> are fresh recordings of the current version, one per shop.
          </li>
          <li>
            The rule that drops repeats of exact findings was written after seeing these results, so the precision it
            adds is not an unseen score.
          </li>
          <li>The judgment columns leave out the exact checks, which are done by code in every system but the single call.</li>
          <li>Incomplete runs lost a call to API errors. They count for quality, but not for cost and time.</li>
          <li>
            Cost uses the paid price of {index.models.join(', ')}: ${index.prices.input.toFixed(2)} per million input
            tokens and ${index.prices.output.toFixed(2)} per million output tokens.
          </li>
        </ul>
      </section>

      <section className="section">
        <h2 className="section-label">Workflow, shop by shop</h2>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Workflow, shop by shop">
          <table className="numbers">
            <thead>
              <tr>
                <th scope="col">Dataset</th>
                <th scope="col">Runs</th>
                <th scope="col">Recall</th>
                <th scope="col">Precision</th>
                <th scope="col">False alarms</th>
                <th scope="col">Cost</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(bench.datasets).map(([id, systems]) => {
                const s = systems.workflow_replayed
                return (
                  <tr key={id}>
                    <th scope="row">Shop {id.split('_')[1]}</th>
                    <td>{s.runs}</td>
                    <td>{percent(s.recall)}</td>
                    <td>{percent(s.precision)}</td>
                    <td>{s.falseAlarms}</td>
                    <td>{dollars(s.cost)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </section>

      <Judge judge={index.judge} />
    </>
  )
}

function Bars({ chart, systems }: { chart: Chart; systems: Record<string, Summary> }) {
  const max = chart.max ?? Math.max(...SYSTEMS.map((s) => chart.get(systems[s.id]) ?? 0))
  return (
    <figure className="chart">
      <figcaption><strong>{chart.title}</strong><span>{chart.hint}</span></figcaption>
      {SYSTEMS.map((s) => {
        const value = chart.get(systems[s.id])
        return (
          <div key={s.id} className="bar-row" title={`${s.name}: ${chart.show(value)} over ${systems[s.id].runs} runs`}>
            <span className="bar-name">{s.name}</span>
            <span className="bar-track">
              <span
                className={s.id === 'workflow_replayed' ? 'bar bar-main' : 'bar'}
                style={{ width: `${((value ?? 0) / max) * 100}%` }}
              />
            </span>
            <span className="bar-value">{chart.show(value)}</span>
          </div>
        )
      })}
    </figure>
  )
}

function Judge({ judge }: { judge: Index['judge'] }) {
  const right = judge.rejections.filter((r) => !r.inAnswerKey)
  const wrong = judge.rejections.filter((r) => r.inAnswerKey)
  return (
    <section className="section">
      <h2 className="section-label">Tested and removed: the judge</h2>
      <p className="lead">
        The workflow used to end with an LLM judge that could reject findings. In {judge.audits} audits it rejected{' '}
        {judge.rejections.length}: {right.length} were false alarms and {wrong.length} were real errors. It added{' '}
        {dollars(judge.costPerAudit)} to every audit, so it was removed.
      </p>
      <ul className="issues">
        {[...right, ...wrong].map((r, n) => (
          <li key={n} className="rejection">
            {r.inAnswerKey
              ? <span className="mark missed"><FiX aria-hidden /> Wrong</span>
              : <span className="mark found"><FiCheck aria-hidden /> Right</span>}
            <div>
              <code>{targetName(r)}</code> <span className="issue-type">{typeName(r.type)}, shop {r.dataset.split('_')[1]}</span>
              <p><Prose text={r.evidence} /></p>
              <p><strong>Judge:</strong> <Prose text={r.reason} /></p>
            </div>
          </li>
        ))}
      </ul>
      <p className="note">
        Shops 101 to 105 are earlier test data, used while the judge's prompt was still being improved.
      </p>
    </section>
  )
}
