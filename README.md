# SandSmith — Agent Observability Dashboard (mini LangSmith)

See **why** your AI agent failed, **how much** it cost, and **which tool call** went wrong — in a simple web dashboard.

## What it does

- **Traces** every function call (LLM, tool, agent) with timing, tokens, cost, input/output, errors.
- **Dashboard** shows a list of runs, a span waterfall, totals, and error details.
- **SDK** you drop into your code with one decorator: `@observe`.

## Quick start (3 steps)

### 1. Install
```bash
cd SandSmith
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
pip install -r requirements.txt
```

### 2. Start backend
```bash
python cli.py start
```
Open `frontend/index.html` in your browser (or `python cli.py dashboard`).

### 3. Run your agent with tracing
```bash
python cli.py run demo.py
```
Refresh the dashboard — you'll see 2 traces (one success, one error).

## Use the SDK in your own code

```python
from sdk import observe

@observe(span_type="llm", model="gpt-4o-mini")
def call_llm(prompt):
    ...  # your LLM call
    return {"text": "...", "_tokens": 450}

@observe(span_type="tool")
def search_web(query):
    ...

@observe(span_type="agent")
def run_agent(query):
    plan = call_llm(query)
    docs = search_web(query)
    return f"Done with {len(docs)} docs"
```

- `span_type`: `"llm"`, `"tool"`, or `"agent"`.
- Return a dict with `_tokens` to record token usage.
- Errors are captured automatically with full traceback.

## CLI commands

| Command | What it does |
|---|---|
| `python cli.py start` | Start backend daemon (PID in `~/.sandsmith/`) |
| `python cli.py stop` | Stop backend |
| `python cli.py status` | Show running state + trace count |
| `python cli.py run script.py` | Run a script with auto-tracing |
| `python cli.py watch .` | Re-run on file changes |
| `python cli.py dashboard` | Open dashboard in browser |
| `python cli.py clear` | Delete all traces |

## API (for integrations)

Base URL: `http://localhost:8000`

- `POST /spans` — ingest one span (JSON).
- `GET /traces?limit=&offset=&status=&name=` — list traces.
- `GET /traces/{id}` — one trace with its spans.
- `DELETE /traces` — clear all.

Auth: set env `SANDSMITH_API_KEY`; clients send header `x-api-key`.

## Configuration

`~/.sandsmith/config.json`:
```json
{"api_url": "http://localhost:8000", "api_key": null, "pricing": {}}
```

Model pricing lives in `pricing.py` (USD per 1k tokens). Add new models there.

## Project layout

```
backend.py     FastAPI + SQLite backend
sdk.py         Tracing SDK (sync + async)
cli.py         CLI (start/stop/run/watch/...)
frontend/      React dashboard (index.html)
pricing.py     Model cost table
tests/         pytest suite
demo.py        Example agent
```

## Run tests

```bash
python -m pytest tests/ -q
```

## Zero-code mode

Set `SANDSMITH_AUTO=1` before running your script to auto-import the SDK:
```bash
set SANDSMITH_AUTO=1
python my_agent.py
```

## Troubleshooting

- **Backend unreachable**: run `python cli.py start` first.
- **No traces showing**: check `~/.sandsmith/backend.log`.
- **Port in use**: `python cli.py start --port 8001` and set `SANDSMITH_API_URL`.

That's it — happy tracing!
