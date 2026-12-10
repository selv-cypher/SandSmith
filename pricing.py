"""Pricing model (USD per 1k tokens)."""
PRICING = {
    "gpt-4o": 0.005,
    "gpt-4o-mini": 0.0003,
    "gpt-4-turbo": 0.01,
    "gpt-3.5-turbo": 0.0015,
    "claude-3-5-sonnet": 0.003,
    "claude-3-opus": 0.015,
    "gemini-2.5-flash": 0.0003,
    "gemini-2.5-pro": 0.00125,
    "llama-3.1-70b": 0.0009,
    "local": 0.0,
}

def cost(model, tokens):
    rate = PRICING.get(model or "local", 0.0)
    return round((tokens / 1000.0) * rate, 6)
