## How is AI System Design different from regular System Design?

In regular [system design](https://outcomeschool.com/blog/system-design), we deal with CPU, RAM, disk, databases, and network.

In AI System Design, we deal with all of these, and on top of that, we deal with:

- **GPUs:** LLMs run on GPUs, not CPUs. GPUs are expensive and limited.
- **Tokens:** LLMs do not work with characters. They work with tokens. Both input and output are billed per token.
- **Long requests:** A single LLM call can take 30 seconds or even minutes. Regular APIs return in milliseconds.
- **Streaming:** LLM responses are [streamed token by token](https://outcomeschool.com/blog/how-does-token-streaming-work). Not a single big response.
- **Non-deterministic output:** The same input can give different outputs. We cannot just unit-test like regular code.
- **Cost per request:** Every API call costs real money. A bug in a loop can burn thousands of dollars overnight.

So all the regular system design concepts (load balancers, caches, queues, databases) still apply. But we have to use them differently because the workload is different.
