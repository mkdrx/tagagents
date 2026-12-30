import { useEffect, useRef, useState } from 'react'
import { FiAlertTriangle, FiCheck, FiChevronDown, FiLoader, FiPlay, FiRotateCcw, FiSkipForward } from 'react-icons/fi'
import { dollars, seconds, targetName, typeName, useData, type Dataset, type RunIssue, type Step } from '../data'
import IssueDetail from './IssueDetail'
import Prose from './Prose'

const WORKER_TEXT: Record<string, string> = {
  naming: 'Unclear names',
  values: 'Suspicious values',
  duplicates: 'Duplicate events',
}

export default function RunTab({ id }: { id: string }) {
  const { data, failed } = useData<Dataset>(id)
  if (failed) return <p className="note">This recording could not be loaded.</p>
  return data && <Replay data={data} />
}

/** Everything on screen follows from one number: seconds since the recorded run started. */
function Replay({ data }: { data: Dataset }) {
  const { run } = data
  const [time, setTime] = useState<number | null>(null)
  const [playing, setPlaying] = useState(false)
  const [openIssue, setOpenIssue] = useState<number | null>(null)
  const startedAt = useRef(0)

  useEffect(() => {
    if (!playing) return
    let frame = requestAnimationFrame(function tick(now) {
      const t = (now - startedAt.current) / 1000
      if (t >= run.seconds) {
        setTime(run.seconds)
        setPlaying(false)
      } else {
        setTime(Math.max(t, 0))
        frame = requestAnimationFrame(tick)
      }
    })
    return () => cancelAnimationFrame(frame)
  }, [playing, run.seconds])

  function start() {
    startedAt.current = performance.now()
    setOpenIssue(null)
    setTime(0)
    setPlaying(true)
  }
  function skip() {
    setPlaying(false)
    setTime(run.seconds)
  }

  const now = time ?? -1
  const finished = time !== null && !playing
  const ended = run.steps.filter((s) => s.ended <= now)
  const shown = ended.flatMap((s) => s.issues)
  const visible = shown.filter((n) => !run.issues[n].dropped)
  const dropped = shown.filter((n) => run.issues[n].dropped)
  const impactDone = ended.some((s) => s.node === 'impact' && !s.error)
  const spent = ended.reduce((sum, s) => sum + s.cost, 0)

  const exact = run.steps.filter((s) => s.kind === 'exact')
  const exactEnded = exact.filter((s) => s.ended <= now)
  const exactFound = exactEnded.reduce((n, s) => n + s.issues.length, 0)
  const modelSteps = run.steps.filter((s) => s.kind && s.kind !== 'exact')
  const modelTasks = [...new Set(modelSteps.map((s) => s.task))]

  const kept = run.issues.filter((i) => !i.dropped)
  const correct = kept.filter((i) => i.inAnswerKey).length
  const wrong = kept.length - correct

  return (
    <>
      <section className="section">
        <div className="run-bar">
          {playing ? (
            <button className="btn btn-secondary" onClick={skip}><FiSkipForward aria-hidden /> Skip to the end</button>
          ) : (
            <button className="btn btn-primary" onClick={start}>
              {finished ? <><FiRotateCcw aria-hidden /> Run again</> : <><FiPlay aria-hidden /> Run audit</>}
            </button>
          )}
          <dl className="stats">
            <div><dt>Time</dt><dd>{seconds(time ?? 0)}</dd></div>
            <div><dt>Cost</dt><dd>{dollars(spent)}</dd></div>
            <div><dt>Issues</dt><dd>{visible.length}</dd></div>
          </dl>
        </div>
        <p className="note">
          Replays a recorded audit of {run.eventCount} collected events against a plan of {run.plannedCount} events,
          at its original speed ({seconds(run.seconds)}).
        </p>
      </section>

      <section className="section">
        <h2 className="section-label">Workflow</h2>
        <div className="flow">
          <Card
            title="Planner" sub="Code, splits the audit into tasks"
            state={now >= 0 ? 'done' : 'idle'}
            result={now >= 0 ? `${exact.length + modelTasks.length} tasks` : ''}
          />
          <Card
            title="Exact checks" sub="Code, one task per event name"
            state={now < 0 ? 'idle' : exactEnded.length === exact.length ? 'done' : 'running'}
            result={now >= 0 ? `${exactEnded.length} tasks, ${exactFound} issues` : ''}
          />
          <div className="workers">
            {modelTasks.map((task) => {
              const steps = modelSteps.filter((s) => s.task === task)
              return (
                <StepCard
                  key={task} now={now} run={run} steps={steps}
                  title={WORKER_TEXT[steps[0].kind!]} sub={`LLM, ${steps[0].events.length} planned events`}
                />
              )
            })}
          </div>
          <StepCard
            now={now} run={run} steps={run.steps.filter((s) => s.node === 'impact')}
            title="Business impact" sub="LLM, says why each issue matters"
          />
        </div>
      </section>

      <section className="section">
        <h2 className="section-label">Issues</h2>
        <p className="visually-hidden" aria-live="polite">
          {finished ? `Audit finished with ${visible.length} issues.` : playing ? 'Audit running.' : ''}
        </p>
        {finished && (
          <p className="verdict">
            Found <strong>{correct} of {data.compare.planted.length}</strong> planted errors, with{' '}
            <strong>{wrong === 0 ? 'no false alarms' : wrong === 1 ? '1 false alarm' : `${wrong} false alarms`}</strong>.
          </p>
        )}
        {time === null && <p className="empty">Run the audit to see the issues come in.</p>}
        <ul className="issues">
          {visible.map((n) => (
            <IssueRow
              key={n} issue={run.issues[n]} data={data} open={openIssue === n} finished={finished}
              showImpact={impactDone} onToggle={() => setOpenIssue(openIssue === n ? null : n)}
            />
          ))}
        </ul>
        {dropped.length > 0 && (
          <>
            <h3 className="mini-label">Dropped by code, already reported by the exact checks</h3>
            <ul className="dropped">
              {dropped.map((n) => (
                <li key={n}><code>{targetName(run.issues[n])}</code> <Prose text={run.issues[n].evidence} /></li>
              ))}
            </ul>
          </>
        )}
      </section>
    </>
  )
}

type State = 'idle' | 'running' | 'retrying' | 'done' | 'failed'

function Card({ title, sub, state, result }: { title: string; sub: string; state: State; result: string }) {
  return (
    <div className={`step ${state}`}>
      <span className="step-icon" aria-hidden>
        {state === 'done' ? <FiCheck />
          : state === 'running' ? <FiLoader className="spin" />
          : state === 'idle' ? <span className="dot" />
          : <FiAlertTriangle />}
      </span>
      <span className="step-text">
        <span className="step-title">{title}</span>
        <span className="step-sub">{sub}</span>
      </span>
      <span className="step-result">{result || (state === 'idle' ? 'waiting' : 'running')}</span>
    </div>
  )
}

function StepCard({ steps, now, run, title, sub }: {
  steps: Step[]
  now: number
  run: Dataset['run']
  title: string
  sub: string
}) {
  const begun = steps.filter((s) => s.started <= now)
  const last = begun.at(-1)
  let state: State = 'idle'
  let result = ''
  if (last && last.ended > now) {
    state = 'running'
    result = last.attempt > 1 ? `running, attempt ${last.attempt}` : ''
  } else if (last?.error) {
    state = begun.length < steps.length ? 'retrying' : 'failed'
    result = state === 'retrying' ? 'API error, retrying' : 'API error'
  } else if (last) {
    state = 'done'
    const found = last.issues.filter((n) => !run.issues[n].dropped).length
    result = [
      last.node === 'worker' && `${found} ${found === 1 ? 'issue' : 'issues'}`,
      seconds(last.ended - steps[0].started),
      dollars(begun.reduce((sum, s) => sum + s.cost, 0)),
      last.attempt > 1 && `${last.attempt} attempts`,
    ].filter(Boolean).join(', ')
  }
  return <Card title={title} sub={sub} state={state} result={result} />
}

function IssueRow({ issue, data, open, finished, showImpact, onToggle }: {
  issue: RunIssue
  data: Dataset
  open: boolean
  finished: boolean
  showImpact: boolean
  onToggle: () => void
}) {
  return (
    <li className="issue">
      <button className="issue-head" aria-expanded={open} onClick={onToggle}>
        <span className={`severity ${issue.severity}`}>{issue.severity}</span>
        <span className="issue-text">
          <code>{targetName(issue)}</code>
          <span className="issue-type">{typeName(issue.type)}</span>
        </span>
        {finished && !issue.inAnswerKey && <span className="flag">False alarm</span>}
        <span className="by">{issue.byCode ? 'code' : 'LLM'}</span>
        <FiChevronDown className="chevron" aria-hidden />
      </button>
      {open && (
        <div className="issue-body">
          <p><Prose text={issue.evidence} /></p>
          <IssueDetail target={issue} data={data} />
          <p><strong>Fix:</strong> <Prose text={issue.fix} /></p>
          {showImpact && issue.impact && <p><strong>Impact:</strong> <Prose text={issue.impact} /></p>}
        </div>
      )}
    </li>
  )
}
