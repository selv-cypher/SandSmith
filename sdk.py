"""SandSmith observability SDK."""
import uuid, time, traceback, functools, requests, json, asyncio, threading
from contextvars import ContextVar
from pricing import cost as calc_cost

_trace_id = ContextVar("trace_id", default=None)
_span_id = ContextVar("span_id", default=None)

import os
API_URL = os.getenv("SANDSMITH_API_URL", "http://localhost:8000") + "/spans"

_queue = []
_lock = threading.Lock()
_flush_threshold = 10

def _flush():
    with _lock:
        batch = list(_queue)
        _queue.clear()
    for item in batch:
        for attempt in range(3):
            try:
                r = requests.post(API_URL, json=item, timeout=2, headers={"x-api-key": __import__("os").getenv("SANDSMITH_API_KEY","")} if __import__("os").getenv("SANDSMITH_API_KEY") else {})
                if r.status_code < 500:
                    break
            except Exception:
                time.sleep(0.2 * (attempt + 1))

def _enqueue(item):
    with _lock:
        _queue.append(item)
        need_flush = len(_queue) >= _flush_threshold
    if need_flush:
        threading.Thread(target=_flush, daemon=True).start()

def observe(span_type="tool", model=None, name=None):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            tid = _trace_id.get() or str(uuid.uuid4())
            parent = _span_id.get()
            sid = str(uuid.uuid4())
            t_tok, s_tok = _trace_id.set(tid), _span_id.set(sid)
            start = time.perf_counter()
            status, result, err, tokens, attrs = "success", None, None, 0, {}
            try:
                result = func(*args, **kwargs)
                if isinstance(result, dict):
                    tokens = result.get("_tokens", tokens)
                    attrs = result.get("_attrs", attrs)
                return result
            except Exception:
                status = "error"
                err = traceback.format_exc()
                raise
            finally:
                latency = round((time.perf_counter() - start) * 1000, 2)
                _trace_id.reset(t_tok)
                _span_id.reset(s_tok)
                c = calc_cost(model, tokens) if model else 0.0
                _enqueue({
                    "id": sid, "trace_id": tid, "parent_id": parent,
                    "name": name or func.__name__, "span_type": span_type, "status": status,
                    "latency_ms": latency, "tokens": tokens, "cost": c,
                    "input": (json.dumps({"args": [repr(a) for a in args], "kwargs": {k: repr(v) for k, v in kwargs.items()}}))[:2000],
                    "output": (json.dumps(result) if result is not None else "")[:2000],
                    "error": err, "attributes": attrs,
                })
        return wrapper
    return decorator

def async_observe(span_type="tool", model=None, name=None):
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            tid = _trace_id.get() or str(uuid.uuid4())
            parent = _span_id.get()
            sid = str(uuid.uuid4())
            t_tok, s_tok = _trace_id.set(tid), _span_id.set(sid)
            start = time.perf_counter()
            status, result, err, tokens, attrs = "success", None, None, 0, {}
            try:
                result = await func(*args, **kwargs)
                if isinstance(result, dict):
                    tokens = result.get("_tokens", tokens)
                    attrs = result.get("_attrs", attrs)
                return result
            except Exception:
                status = "error"
                err = traceback.format_exc()
                raise
            finally:
                latency = round((time.perf_counter() - start) * 1000, 2)
                _trace_id.reset(t_tok)
                _span_id.reset(s_tok)
                c = calc_cost(model, tokens) if model else 0.0
                loop = asyncio.get_event_loop()
                loop.run_in_executor(None, _enqueue, {
                    "id": sid, "trace_id": tid, "parent_id": parent,
                    "name": name or func.__name__, "span_type": span_type, "status": status,
                    "latency_ms": latency, "tokens": tokens, "cost": c,
                    "input": (json.dumps({"args": [repr(a) for a in args], "kwargs": {k: repr(v) for k, v in kwargs.items()}}))[:2000],
                    "output": (json.dumps(result) if result is not None else "")[:2000],
                    "error": err, "attributes": attrs,
                })
        return wrapper
    return decorator
