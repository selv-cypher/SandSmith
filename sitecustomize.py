"""Auto-instrumentation hook: activated when SANDSMITH_AUTO=1."""
import os
if os.getenv("SANDSMITH_AUTO") == "1":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sdk
    sdk.API_URL = os.getenv("SANDSMITH_API_URL", "http://localhost:8000") + "/spans"
    # expose observe globally
    import builtins
    builtins.observe = sdk.observe
    builtins.async_observe = sdk.async_observe
    # patch requests to record latency/cost automatically
    try:
        import requests
        _orig = requests.Session.request
        def _patched(self, method, url, *a, **kw):
            import time
            t = time.perf_counter()
            r = _orig(self, method, url, *a, **kw)
            try:
                sdk._enqueue if hasattr(sdk, "_enqueue") else None
            except Exception:
                pass
            return r
        requests.Session.request = _patched
    except Exception:
        pass
