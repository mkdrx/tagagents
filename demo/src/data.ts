// Shapes of the files written by scripts/export_demo.py.
import { useEffect, useState } from 'react'

export interface Usage {
  calls: number
  inputTokens: number
  outputTokens: number
  cost: number
}

export interface Target {
  type: string
  byCode: boolean
  event: string
  param: string | null
  related: string | null
  eventIds: string[]
}

export interface Issue extends Target {
  severity: 'low' | 'medium' | 'high' | 'critical'
  evidence: string
  fix: string
  impact: string | null
  inAnswerKey: boolean
}

export interface RunIssue extends Issue {
  dropped: boolean
}

export interface Step extends Usage {
  node: 'planner' | 'worker' | 'impact' | 'report'
  task: string | null
  kind: 'exact' | 'naming' | 'values' | 'duplicates' | null
  events: string[]
  attempt: number
  started: number
  ended: number
  error: string | null
  issues: number[]
}

export interface Param {
  name: string
  type: string
  description: string
  required: boolean
  allowed_values: string[] | null
  required_consent: string[]
}

export interface EventSpec {
  name: string
  description: string
  parameters: Param[]
  required_consent: string[]
}

export interface TrackedEvent {
  event_id: string
  event_name: string
  consent: Record<string, string>
  params: Record<string, unknown>
}

export type SystemId = 'single_llm' | 'workflow'

export interface Dataset {
  id: string
  model: string
  run: Usage & {
    seconds: number
    eventCount: number
    plannedCount: number
    steps: Step[]
    issues: RunIssue[]
  }
  compare: {
    systems: Record<SystemId, Usage & { repeat: number; seconds: number; found: number; wrong: Issue[] }>
    planted: (Target & { note: string; foundBy: SystemId[] })[]
  }
  plan: EventSpec[]
  events: Record<string, TrackedEvent>
}

export interface Summary {
  runs: number
  failedRuns: number
  precision: number | null
  recall: number | null
  judgmentPrecision: number | null
  judgmentRecall: number | null
  falseAlarms: number
  trapsHit: number
  traps: number
  cost: number | null
  seconds: number | null
}

export interface Benchmark {
  id: string
  label: string
  systems: Record<string, Summary>
  datasets: Record<string, Record<string, Summary>>
}

export interface Index {
  datasets: { id: string; group: string; label: string; events: number }[]
  notReplayed: string[]
  models: string[]
  prices: { input: number; output: number }
  benchmark: Benchmark[]
  judge: {
    audits: number
    costPerAudit: number
    rejections: (Issue & { dataset: string; reason: string })[]
  }
}

const cache = new Map<string, Promise<unknown>>()

function load<T>(name: string): Promise<T> {
  let request = cache.get(name)
  if (!request) {
    request = fetch(`/data/${name}.json`).then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`)
      return r.json()
    })
    request.catch(() => cache.delete(name))
    cache.set(name, request)
  }
  return request as Promise<T>
}

export function useData<T>(name: string): { data: T | null; failed: boolean } {
  const [state, setState] = useState<{ name: string; data: T | null; failed: boolean }>()
  useEffect(() => {
    let current = true
    load<T>(name).then(
      (data) => current && setState({ name, data, failed: false }),
      () => current && setState({ name, data: null, failed: true }),
    )
    return () => {
      current = false
    }
  }, [name])
  return state?.name === name ? state : { data: null, failed: false }
}

export const percent = (v: number | null) => (v === null ? 'n/a' : `${(v * 100).toFixed(1)}%`)
export const seconds = (v: number | null) => (v === null ? 'n/a' : `${v.toFixed(1)} s`)
export const dollars = (v: number | null) => (v === null ? 'n/a' : `$${v.toFixed(4)}`)
export const typeName = (type: string) => type.replaceAll('_', ' ')
export const targetName = (t: Target) =>
  t.related ? `${t.event} / ${t.related}` : t.param ? `${t.event}.${t.param}` : t.event
