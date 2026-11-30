## Cost Optimization

AI is expensive. Cost optimization is a daily activity.

Common ways to reduce cost:

### 1. Use a cheaper model when possible

Route easy queries to a cheaper model (like Haiku) and only use the expensive model (like Opus) for hard queries.

### 2. Use prompt caching

For long system prompts, prompt caching cuts input cost by up to 90%.

### 3. Use semantic cache

For repeated questions, semantic cache returns the saved answer without calling the LLM at all.

### 4. Shorter outputs

Train users (with prompt instructions like "answer in 2 sentences") or hard limits (`max_tokens`) to keep outputs short. Output tokens are usually 4x to 5x more expensive than input tokens.

### 5. Self-host smaller models

For high-volume low-difficulty tasks (like classification or summarization of short text), self-host a small model on our own GPU. The fixed GPU cost can be cheaper than per-token API cost at scale.

### 6. Batch inference

For non-urgent jobs (like overnight batch processing), use batch APIs (OpenAI batch, Anthropic batch). These are usually 50% cheaper than real-time APIs.

### 7. Better retrieval (for RAG)

A good RAG retrieves only the relevant chunks, so the LLM has less to read. Bad RAG dumps too much context, which is slow and expensive.

I personally believe that cost optimization is a habit, not a one-time task. Watch the cost dashboard the same way we watch latency, and apply these levers based on our use case.

Cost optimization is a never-ending job. Every team has someone who watches the cost dashboard daily.
