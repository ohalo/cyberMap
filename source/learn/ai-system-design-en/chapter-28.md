## AI Gateway

In real production, our app does not call OpenAI, Anthropic, or our self-hosted vLLM directly. We put a single layer in between, called the **AI Gateway** (also called LLM Gateway). I will highly recommend treating the AI Gateway as one of the first pieces of infrastructure to build, because every other concern (cost, rate limiting, caching, guardrails, observability) becomes much easier once we have it.

Put simply, **an AI Gateway is a reverse proxy specialized for LLM traffic.**

A regular API gateway routes HTTP requests. An AI Gateway also understands tokens, prompts, streaming, and cost. It is the single point where every LLM call in our company flows through. We have a detailed blog on [How does an LLM Gateway work?](https://outcomeschool.com/blog/llm-gateway) that explains what happens to a request step by step inside the gateway.

A typical AI Gateway sits like this:

```
+--------+         +-------------+         +-------------------+
|  App   | ------> | AI Gateway  | ------> | OpenAI / Claude   |
+--------+         |             | ------> | Gemini / Llama    |
                   |             | ------> | Self-hosted vLLM  |
                   +-------------+         +-------------------+
```

What does the AI Gateway give us?

- **Single endpoint, many models:** Our app calls one URL with a standard schema. The gateway figures out which provider and model to send it to. Switching from GPT-5.5 to Claude Opus 4.8 is a config change, not a code change.
- **Multi-provider failover:** If OpenAI is down, the gateway falls back to Anthropic without our app even knowing.
- **Centralized cost tracking:** Every call is tagged with user, team, feature, and request ID. Cost dashboards become trivial.
- **Centralized rate limiting and quotas:** All the multi-dimensional rate limits (TPM, RPM, concurrent, cost-based) live here, not in every microservice.
- **Centralized caching:** Prompt cache and semantic cache run inside the gateway.
- **Centralized guardrails:** Input and output guardrails run as gateway policies. One place to enforce safety across the whole company.
- **Audit logs:** Every prompt and response is logged for debugging and compliance.
- **Observability:** Latency, token usage, errors, cache hit rates - all in one dashboard.

Tools used: Portkey, LiteLLM, Kong AI Gateway, Envoy AI Gateway, TrueFoundry, AWS Bedrock (acts as a gateway too).

A few things we must get right when designing an AI Gateway:

- **Pass-through streaming:** Streaming has to flow through without buffering. A naive gateway that buffers the full response before sending kills the SSE experience. Token counts are logged from the final SSE event.
- **Low gateway latency:** The gateway adds overhead on every call. We want this overhead under 10 ms.
- **Circuit breakers:** If the gateway itself is unhealthy, the app should fall back to a direct call to the model provider.
- **Multi-region deployment:** For low latency and reliability, we deploy the gateway in multiple regions and route users to the nearest one.

Once we have an AI Gateway, every other concern in this blog (rate limiting, cost, caching, guardrails, observability) gets a single home. This is why an AI Gateway is one of the first pieces of infrastructure any serious AI team builds.
