## Multi-Tenancy

Most AI products serve multiple customers. Each customer has its own data, prompts, and budget. This is **multi-tenancy**.

In a multi-tenant AI system, we need:

- **Per-tenant rate limits:** Customer A cannot eat all the tokens.
- **Per-tenant quotas:** Customer A pays for X tokens per month.
- **Per-tenant cost tracking:** We know how much we are spending serving each customer.
- **Per-tenant data isolation:** Customer A's RAG documents are never returned to Customer B.
- **Per-tenant prompt customization:** Customer A can have custom system prompts that customize the behavior.

Multi-tenancy is hard in AI because everything is shared: the GPU, the inference server, the cache. We have to be careful that one customer's data does not leak into another customer's response, especially through caches.

Here, the AI Gateway makes our life easy. Once every LLM call flows through the gateway, per-tenant limits, quotas, and isolation become a single configuration instead of code scattered across the system.
