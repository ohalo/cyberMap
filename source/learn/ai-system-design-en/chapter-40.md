## Observability in AI Systems

In regular systems, we monitor CPU, RAM, and request latency.

In AI systems, we monitor a lot more:

- **Latency** (TTFT, total time, tokens per second)
- **Token usage** (input tokens, output tokens, per user, per endpoint)
- **Cost** (dollars per user, per feature, per day)
- **Quality metrics** (how often does the model produce wrong answers, refused answers, hallucinations)
- **Tool call success rate** (in agentic systems, how often does each tool succeed)
- **Cache hit rate** (KV cache, prompt cache, semantic cache)
- **GPU utilization** (are our expensive GPUs idle or fully used)

Observability tools for AI: Langfuse, Helicone, Arize Phoenix, LangSmith, Weights & Biases.

These tools log every LLM call along with the prompt, response, latency, cost, and any tool calls. We can then drill down into a single user session and see exactly what happened.

This is much more detailed than regular **APM (Application Performance Monitoring)** tools. In AI, we have to log the actual prompts and responses (with proper privacy) because that is the only way to debug a hallucination.

For AI Agents, this becomes even more important, because one user request can turn into dozens of LLM calls and tool calls. [**AI Agent Observability**](https://outcomeschool.com/blog/ai-agent-observability) **is the practice of recording and understanding everything an AI Agent does internally, step by step, so that we can see why it behaved the way it did.** It is built on two words:

- **A span is a record of one single step or operation inside the agent.**
- **A trace is the complete record of one full run of the agent, made up of many spans.**

Let's say a user asks a flight booking agent to book a flight. That full run is one **trace**. Inside it, each step is a **span**: receive the request, the LLM decides to search, call the flight search tool, read the results, the LLM picks the cheapest flight, call the booking tool, return the confirmation. Each span records the input, the output, the time taken, the tokens, and any error. Spans can be nested, so the trace becomes a tree that shows the full structure of the agent's work.

When something goes wrong, we open the trace and see exactly which step failed and why. The industry standard for this is **OpenTelemetry**, and most AI observability tools support it.

**Note:** Observability tells us what the agent did. Evaluation tells us how good it was. Observability comes first and gives us the raw data. Evaluation then uses that data to score the system.
