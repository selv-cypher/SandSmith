import time
from sdk import observe

@observe(span_type="llm", model="gemini-2.5-flash")
def call_llm(prompt):
    time.sleep(0.4)
    return {"text": f"Plan for: {prompt}", "_tokens": 450}

@observe(span_type="tool")
def search_web(query):
    time.sleep(0.25)
    if "crash" in query:
        raise RuntimeError("Search API 503: Service Unavailable")
    return ["Result 1", "Result 2"]

@observe(span_type="agent")
def run_agent(query):
    plan = call_llm(query)
    docs = search_web(query)
    return f"Done with {len(docs)} docs based on {plan['text']}"

# 1. Successful run
run_agent("latest AI news")

# 2. Failing run
try:
    run_agent("crash test")
except Exception:
    print("Caught expected agent error — check the dashboard!")