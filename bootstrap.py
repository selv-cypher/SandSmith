import os
os.environ.setdefault("SANDSMITH_API_URL", os.getenv("SANDSMITH_API_URL", "http://localhost:8000"))
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdk
# point SDK at configured URL
sdk.API_URL = os.getenv("SANDSMITH_API_URL", sdk.API_URL) + "/spans"
PY
# make observe available globally
from sdk import observe, async_observe
__builtins__["observe"] = observe
__builtins__["async_observe"] = async_observe
