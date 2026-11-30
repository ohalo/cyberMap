## AI System Design FAQs

### What is AI System Design?

AI System Design is the discipline of designing the complete system around an AI model, especially a Large Language Model (LLM), so that it can serve real users in a way that is fast, cheap, reliable, safe, and measurable. It covers inference servers, GPUs, caching, RAG, vector databases, AI Agents, guardrails, evaluation, observability, and cost.

### How is AI System Design different from regular System Design?

All the regular System Design concepts like load balancers, caches, queues, and databases still apply. On top of them, AI System Design deals with GPUs, tokens, long streamed responses, non-deterministic output, and a real cost on every request. So, we use the same building blocks differently, and we add new ones like the inference server, the vector database, the AI Gateway, guardrails, and evals.

### What are the most important topics for an AI System Design interview?

The most important topics are the inference server and GPUs, prefill and decode, TTFT and throughput, KV Cache and prompt caching, semantic caching, LLM routing, RAG with hybrid search and reranking, AI Agents with tool calling and MCP, multi-agent systems, streaming, rate limiting, the AI Gateway, guardrails and prompt injection, evaluation with LLM as a Judge, observability, and cost estimation. All of these are covered in this guide.

### How do I answer an AI System Design interview question?

Follow the 8-step framework in this guide: Requirements, AI Objective, Data Preparation, Architecture Design, Model Selection and Prompting, Evaluation, Deployment and Serving, and Monitoring. Start with the simplest design that works, and add complexity only when the requirements need it.

### When should I use RAG and when should I use fine-tuning?

RAG gives the model new knowledge, like our company documents. Fine-tuning gives the model new behavior, like a format, a tone, or a narrow skill. For most applications, better prompting plus RAG is enough. Fine-tuning is worth it only when we have a very narrow task and lots of high-quality training data.

### When should I use an AI Agent and when should I use a fixed workflow?

Use a fixed workflow (AI Orchestration) when the steps are known in advance. It is more predictable, cheaper, and easier to debug. Use an AI Agent only when the steps cannot be known in advance and the LLM must decide what to do next. In real systems, we often use a fixed workflow for the overall flow, and an agent inside one open-ended step.

### How do we reduce the cost of an LLM application?

Route easy queries to cheaper models, use prompt caching for long repeated prompts, use a semantic cache for repeated questions, keep outputs short, use batch APIs for non-urgent jobs, retrieve fewer but better chunks in RAG, and self-host small models for high-volume simple tasks.

### How do we reduce the latency of an LLM application?

Stream the response, use prompt caching to reduce TTFT, pick a smaller or faster model where possible, keep the prompt short, use speculative decoding and quantization on self-hosted models, and deploy close to the users. For voice agents, stream every stage and overlap them.

### What is the difference between MCP, A2A, and Agent Skills?

MCP connects an agent to tools and data sources. A2A connects an agent to other agents as peers. Agent Skills give an agent our know-how, our steps, and our format, loaded only when needed. They are complementary, not competing.

### How do we protect an AI Agent from prompt injection?

Assume the model will be hijacked, and design the system so that a hijacked model still cannot cause serious harm. Give the agent the least privilege, put every hard rule in code instead of the prompt, ask a human before irreversible actions, allowlist outgoing links and network calls, separate the untrusted data from the model that has tools, log everything, and red team before every release.

### Who created this AI System Design guide?

This AI System Design guide is prepared and maintained by Amit Shekhar, Founder of [Outcome School](https://outcomeschool.com). He has taught and mentored many developers, and their efforts landed them high-paying tech jobs, helped many tech companies in solving their unique problems, and created many open-source libraries being used by top companies.

---

If this AI System Design guide helped you, please give it a star ⭐ and share it with your friends and colleagues who want to learn AI System Design.

Prepare yourself for AI Engineering Interview: [AI Engineering Interview Questions](https://github.com/amitshekhariitbhu/ai-engineering-interview-questions)

Learn AI Engineering step by step: [AI Engineering Course](https://github.com/amitshekhariitbhu/ai-engineering-course)

Join the [AI and Machine Learning](https://outcomeschool.com/program/ai-and-machine-learning) program at Outcome School to learn all of these in depth.

[**Read all of our high-quality blogs here.**](https://outcomeschool.com/blog)
