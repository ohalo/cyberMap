## AI System Design Interview Questions

These are the most common AI System Design interview questions. For each one, the 8-step framework above works, and the hints tell us which building blocks matter the most.

- **Design a customer support chatbot on company documents.** RAG, hybrid search, reranking, prompt caching, guardrails, escalation to a human, and evals with LLM as a Judge.
- **Design ChatGPT (a general chat assistant at scale).** Inference servers, prefill and decode, continuous batching, streaming with SSE, model routing, context window management, memory, and back-of-the-envelope GPU estimation.
- **Design a Perplexity-like AI search engine.** Web retrieval, hybrid search, reranking, citations in the answer, semantic cache, and streaming.
- **Design an AI coding agent like Claude Code or Cursor.** The agent loop, tool calling, codebase RAG, sandboxing, permissions, SubAgents, context compaction, and verification with tests.
- **Design a real-time voice AI agent.** Streaming STT, LLM, and TTS, the latency budget, turn detection, barge-in, telephony, and tool calling.
- **Design a multi-agent research assistant.** Orchestrator and workers, SubAgents, parallel coordination, shared memory, cost limits, and tracing.
- **Design an LLM inference platform for many teams.** vLLM or SGLang, GPU autoscaling with warm pools, load balancing by outstanding tokens, prefix-aware routing, prefill-decode disaggregation, and multi-tenancy.
- **Design an AI Gateway for a company.** Multi-provider failover, rate limiting on tokens and cost, caching, guardrails, audit logs, and observability.
- **Design a document question-answering system for long legal contracts.** Document parsing, structure-aware chunking, Vectorless RAG or GraphRAG, and faithfulness evals.
- **Design a semantic cache for LLM responses.** Embeddings, vector search, the similarity threshold, per-tenant isolation, and invalidation.
- **Design an on-device AI assistant.** Small Language Models, quantization, distillation, and hybrid on-device and cloud routing.
- **Design an evaluation and monitoring pipeline for an LLM product.** Eval sets, LLM as a Judge, agent trajectory evaluation, traces and spans, and alerts on cost and quality.

For more practice, use [AI Engineering Interview Questions and Answers](https://github.com/amitshekhariitbhu/ai-engineering-interview-questions).
