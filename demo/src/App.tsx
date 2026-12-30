import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { FiDatabase, FiFileText } from 'react-icons/fi'
import { useData, type Index } from './data'
import RunTab from './components/RunTab'
import CompareTab from './components/CompareTab'
import BenchmarkTab from './components/BenchmarkTab'
import DataPanel from './components/DataPanel'

const TABS = [
  { id: 'run', label: 'Run' },
  { id: 'compare', label: 'Compare' },
  { id: 'benchmark', label: 'Benchmark' },
] as const
type TabId = (typeof TABS)[number]['id']

const tabFromUrl = (): TabId => TABS.find((t) => `#${t.id}` === location.hash)?.id ?? 'run'

export default function App() {
  const { data: index, failed } = useData<Index>('index')
  const [tab, setTab] = useState(tabFromUrl)
  const [chosen, setChosen] = useState<string>()
  const buttons = useRef<Partial<Record<TabId, HTMLButtonElement | null>>>({})

  useEffect(() => {
    const sync = () => setTab(tabFromUrl())
    addEventListener('hashchange', sync)
    return () => removeEventListener('hashchange', sync)
  }, [])

  function open(id: TabId) {
    history.replaceState(null, '', `#${id}`)
    setTab(id)
  }

  function onKey(e: KeyboardEvent) {
    const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!step) return
    const at = TABS.findIndex((t) => t.id === tab)
    const next = TABS[(at + step + TABS.length) % TABS.length].id
    open(next)
    buttons.current[next]?.focus()
  }

  const dataset = chosen ?? index?.datasets[0]?.id

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <h1 className="wordmark">Tag<span>Agents</span></h1>
          <div className="tabs" role="tablist" aria-label="Demo sections" onKeyDown={onKey}>
            {TABS.map((t) => (
              <button
                key={t.id}
                ref={(el) => { buttons.current[t.id] = el }}
                id={`tab-${t.id}`}
                className="tab"
                role="tab"
                aria-selected={tab === t.id}
                aria-controls="panel"
                tabIndex={tab === t.id ? 0 : -1}
                onClick={() => open(t.id)}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>
      </header>

      <main className="container">
        <div className="intro">
          <p className="intro-text">
            An LLM workflow with parallel workers that audits analytics tracking.{' '}
            <span>
              It compares the events a site sends with its tracking plan. Code checks the facts, LLMs handle the
              judgment calls.
            </span>
          </p>
          <span className="badge"><FiDatabase aria-hidden /> Recorded from real runs</span>
        </div>

        <div id="panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
          {failed && <p className="note">The recorded data could not be loaded. Reload the page to try again.</p>}
          {index && dataset && (
            <>
              {tab !== 'benchmark' && <Picker index={index} value={dataset} onChange={setChosen} />}
              {tab === 'run' && <RunTab key={dataset} id={dataset} />}
              {tab === 'compare' && <CompareTab key={dataset} id={dataset} />}
              {tab === 'benchmark' && <BenchmarkTab index={index} />}
            </>
          )}
        </div>
      </main>

      <footer className="footer">
        <span>Synthetic GA4-style shop data with planted errors. Model: {index?.models.join(', ')}</span>
        <span className="mono">Python · LangGraph · React</span>
      </footer>
    </>
  )
}

function Picker({ index, value, onChange }: { index: Index; value: string; onChange: (id: string) => void }) {
  const [showData, setShowData] = useState(false)
  const groups = [...new Set(index.datasets.map((d) => d.group))]
  const label = index.datasets.find((d) => d.id === value)?.label ?? ''
  return (
    <section className="section">
      <div className="picker-head">
        <h2 className="section-label">Dataset</h2>
        <button className="btn btn-secondary" aria-haspopup="dialog" onClick={() => setShowData(true)}>
          <FiFileText aria-hidden /> View data from Shop {label}
        </button>
      </div>
      <div className="picker">
        {groups.map((group) => (
          <div key={group} className="picker-group" role="group" aria-label={`${group} datasets`}>
            <span className="picker-name">{group}</span>
            {index.datasets.filter((d) => d.group === group).map((d) => (
              <button key={d.id} className="chip" aria-pressed={d.id === value} onClick={() => onChange(d.id)}>
                Shop {d.label}
              </button>
            ))}
          </div>
        ))}
      </div>
      <p className="note">
        {value.startsWith('hard')
          ? 'Harder: 22 planted errors and 12 traps, which look wrong but are explained by the plan.'
          : 'Standard: 20 planted errors in a small online shop, plus a few harmless oddities.'}
      </p>
      {showData && <DataPanel id={value} label={label} onClose={() => setShowData(false)} />}
    </section>
  )
}
