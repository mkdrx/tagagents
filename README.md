# TagAgents

An LLM workflow with parallel workers that audits analytics tracking. It compares the events a site sends with its tracking plan and reports each issue with evidence and a suggested fix.

Code checks the facts, LLMs handle the judgment calls.

**[Live demo](https://tagagents.vercel.app/)**

![The Run tab of the demo](docs/demo.png)

## How it works

```mermaid
flowchart LR
    A[Plan + events] --> P[Planner]
    P --> E[Exact checks]
    P --> N[Unclear names]
    P --> V[Suspicious values]
    P --> D[Duplicate events]
    E & N & V & D --> I[Business impact]
    I --> R[Report]
```

| Step | Done by | What it does |
|---|---|---|
| Planner | Code | Splits the audit into tasks, so no event is skipped |
| Exact checks | Code | Missing parameters, wrong types, invalid values, consent violations, undocumented events and parameters |
| Judgment checks | LLM, in parallel | Unclear names, suspicious values, duplicate events |
| Business impact | LLM | Explains why each issue matters |

Code drops LLM findings that name events or parameters that don't exist, or that repeat an exact finding. If a task keeps failing, the audit continues and the report lists what was not checked.

Built with Python, LangGraph, Pydantic and Gemini.

## Results

Measured on synthetic shop data with planted errors and a separate answer key. The harder datasets add 12 traps each: values and events that look wrong but that the plan explains.

| | Standard: recall | Standard: precision | Harder: recall | Harder: precision | Cost per audit | Median time |
|---|---|---|---|---|---|---|
| Code only | 60.0% | 100.0% | 54.5% | 100.0% | $0 | under 0.1 s |
| Single LLM call | 59.3% | 89.0% | 45.8% | 79.6% | $0.009 to $0.010 | 5 to 8 s |
| Code + one LLM call | 85.7% | 99.2% | 76.1% | 97.6% | $0.004 to $0.005 | 4 to 5 s |
| **Workflow** | **100.0%** | **100.0%** | **92.0%** | **98.8%** | $0.008 to $0.010 | 17 to 23 s |

Five standard and four harder datasets, three runs each (code only: one). All systems use `gemini-3.5-flash-lite`.

The workflow row applies the current code to recorded model answers. The rule that drops repeats was added after seeing these results, so its precision is slightly optimistic. Fresh runs of the current version, one per dataset, reached 99.0% recall on the standard data and 92.0% on the harder data. Runs cut short by API errors were repeated. Full reports: [standard](eval/results_final.md), [harder](eval/results_hard.md).

### Tested and removed: an LLM judge

An earlier version had an LLM judge that could reject findings. In 42 audits it rejected 2 false alarms and 6 real errors, and added time and cost, so it was removed.

## Limitations

- The data is synthetic. The events are GA4-style, but the tool does not connect to GA4 or read its exports.
- Suspicious values are the weak spot. On the harder data, the workflow repeatedly missed a checkout worth 0 with no coupon to explain it.
- It is slower than a single call.
- Only one model has been tested.

## Run it

Requires [uv](https://docs.astral.sh/uv/) and a Gemini API key.

```bash
uv sync
cp .env.example .env    # then add your key
uv run tagagents data/dev/plan.json data/dev/events.json
```

Add `--json report.json` to save the report as JSON as well.

```bash
uv run pytest                                              # tests, no API calls
uv run python -m eval.run_eval --split hard --report-only  # rebuild a results report, no API calls
```

## Demo

The [live demo](https://tagagents.vercel.app/) replays recorded audits in the browser, with no backend or API key. To run it locally:

```bash
cd demo
npm install
npm run dev
```

`uv run python -m scripts.export_demo` rebuilds its data from the recorded runs.

## Project structure

```
src/tagagents/   the auditor: checks, workflow graph, LLM client
scripts/         dataset generator and demo export
data/            tracking plans and events
eval/            answer keys, scoring, recorded runs, reports
demo/            the demo site (React, TypeScript)
tests/
```
