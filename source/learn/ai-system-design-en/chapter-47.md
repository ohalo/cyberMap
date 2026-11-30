## Fault Tolerance

AI systems fail in many new ways:

- The model API is down (provider outage)
- The GPU runs out of memory mid-generation
- The model returns an unexpected format (broken JSON)
- The vector DB is slow
- A long agent loop hits a timeout

We design for these.

### Timeouts

Every LLM call has a timeout. If it takes too long, we kill it and either fail or retry.

### Retries with Backoff

On transient errors (rate limits, 5xx), we retry with exponential backoff.

### Fallback Models

If the primary model is down, we automatically switch to a secondary model. Like primary = GPT-5.5, fallback = Claude Opus 4.8.

### Graceful Degradation

If the AI feature fails, the app does not crash. It falls back to a simpler experience: "AI is currently unavailable. Please try again later."

### Output Validation

Always validate the LLM output before using it. If we asked for JSON and got something else, retry with a stricter prompt.

Tools that handle this for us: LiteLLM, LangChain, Helicone, Portkey.

Here, we have built fault tolerance the same way we build it for any other system - timeouts, retries, fallbacks, and graceful degradation - but with the AI-specific twist that the failure modes also include broken JSON, runaway agent loops, and provider outages. Now, our AI system can fail without breaking the user experience.
