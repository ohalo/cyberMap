## Prefill and Decode: The Two Phases of LLM Inference

Now, let's understand why TTFT and TPS behave so differently. The answer lies in how an LLM actually answers a request. Every request goes through two distinct phases.

- **Prefill** is the first phase. It reads and processes the whole input prompt.
- **Decode** is the second phase. It generates the output tokens one at a time.

In simple words, **prefill is the model reading our question, and decode is the model writing the answer.** We have a detailed blog on [Prefill vs Decode](https://outcomeschool.com/blog/prefill-vs-decode-llm-inference-optimization) that explains both phases step by step.

Both phases use the exact same model and the exact same weights. Only the way the two phases work is different, and that small difference changes everything.

### Prefill

**Prefill is the phase where the model reads and processes our entire input prompt in one single pass and produces the very first output token.**

Let's say a student walks into an exam hall. Before writing anything, the student silently reads the entire question paper. This reading-the-whole-paper part is prefill.

Because the whole prompt is already known up front, the model can process every input token at the same time. While reading the prompt, it also computes and stores the Key (K) and Value (V) of every input token. All of these stored Keys and Values together form the **KV Cache** (we will learn about it in detail soon). At the end of prefill, the model produces the very first output token.

**Prefill is compute-bound.** It multiplies big tables of numbers with big tables of numbers, which is exactly what GPUs are built for. The math units of the GPU stay very busy, often approaching 90 percent or more on large prompts.

Longer prompts mean longer prefill. So, **faster prefill means sooner we see the first token (lower TTFT).**

### Decode

**Decode is the phase where the model generates the output tokens one at a time, reusing the KV Cache that prefill prepared.**

Continuing our exam example, the student now starts writing the answer, word by word. This slow, word-by-word writing is decode.

In decode, only one token is processed per step. The math for one token is tiny. But to produce even that one token, the GPU must still read the entire model weights and the whole growing KV Cache from its memory. So, the GPU spends most of its time waiting for data to arrive, and its math units sit only around 20 to 40 percent busy for a single request.

**Decode is memory-bandwidth-bound.** Think of a chef who must walk into a giant pantry, grab one ingredient, walk back, chop it, and repeat, one ingredient per trip. The walking back and forth (moving data from memory) takes far longer than the chopping (the tiny math).

For a typical request, prefill finishes in a fraction of a second, but decode can run for several seconds. So, **faster decode means faster we see the rest of the answer (lower TPOT).**

Let me tabulate the differences between Prefill and Decode for your better understanding.

| Aspect          | Prefill                                                 | Decode                                                |
| --------------- | ------------------------------------------------------- | ----------------------------------------------------- |
| What it does    | Processes the whole input prompt                        | Generates output tokens one by one                    |
| Parallelism     | Parallel (all prompt tokens at once)                    | Sequential (one token at a time)                      |
| Steps           | One big step                                            | Many small steps                                      |
| Bottleneck      | Compute-bound (limited by math speed)                   | Memory-bandwidth-bound (limited by data movement)     |
| GPU utilization | High (math units busy, can approach 90 percent or more) | Low (math units mostly idle, around 20 to 40 percent) |
| KV cache action | Writes the cache                                        | Reads and extends the cache                           |
| Latency metric  | Time To First Token (TTFT)                              | Time Per Output Token (TPOT)                          |
| Cost driver     | Grows with prompt length                                | Streams full weights plus KV cache every step         |

This split explains a lot of AI System Design. It is why input tokens are cheaper than output tokens. It is why a long prompt makes the first token slow. And it is why so many optimizations focus on the decode phase.

### Chunked Prefill

But, here is the catch. When prefill and decode run on the same GPU, they fight with each other. A very long prompt's prefill runs as one giant step. While that giant step runs, it hogs the GPU and freezes the token streaming of other users who are already in their decode phase. Their answers stutter.

**Chunked prefill** splits one long prompt's prefill into several smaller chunks, and slips small decode steps in between the chunks.

```
WITHOUT chunked prefill:
  long prompt: [============= ONE BIG PREFILL =============]
  other users: tok ....... (frozen, stuttering) ....... tok

WITH chunked prefill:
  long prompt: [chunk 1][chunk 2][chunk 3][chunk 4][chunk 5]
  other users: tok   tok   tok   tok   tok   tok
                  ^ a decode step slips in between the chunks
```

Here, we can see that one giant prefill freezes the other users, while chunked prefill lets their tokens keep flowing between the chunks. It is like a chef with one stove. If a customer orders a huge banquet, cooking it all at once freezes every other table's food. Instead, the chef cooks the banquet in small batches, slipping in the quick single dishes between them.

**Note:** Chunked prefill protects ongoing answers from stalling. It does not make prefill itself faster.

### Prefill-Decode Disaggregation

At large scale, we can go one step further. So, here comes [**Prefill-Decode Disaggregation**](https://outcomeschool.com/blog/prefill-decode-disaggregation) to the rescue.

**Prefill-Decode Disaggregation = Prefill + Decode + Disaggregation**, where disaggregation simply means separating things that were joined together.

**Prefill-Decode Disaggregation is the technique of running the prefill phase and the decode phase on separate GPUs, so that they never fight for the same hardware.**

In simple words, we have one group of GPUs whose only job is to read prompts, and another group of GPUs whose only job is to write answers. There are four main parts:

- **Router:** Receives every request and decides which prefill worker and which decode worker will handle it.
- **Prefill workers:** GPUs that only do prefill. They process the prompt, produce the first token, and build the KV Cache. They are tuned for heavy compute.
- **Decode workers:** GPUs that only do decode. They receive the KV Cache and generate the answer one token at a time. They are tuned for fast memory access.
- **KV Cache transfer:** The bridge between the two. The prefill worker sends the KV Cache to the decode worker over a very fast connection like NVLink, InfiniBand, or RDMA.

The flow looks like below:

```
Request
   |
   v
[Router] --> picks a Prefill worker and a Decode worker
   |
   v
[Prefill worker] --> reads the full prompt
                 --> builds the KV Cache
                 --> produces the first token
   |
   v  (KV Cache is sent over the network)
   |
[Decode worker]  --> loads the KV Cache
                 --> writes token 2, token 3, token 4 ...
   |
   v
Answer streamed to the user
```

Let's take one request with example numbers, just for the sake of understanding. A user sends a prompt of 4000 tokens and the answer will be 200 tokens long. The prefill worker processes all 4000 tokens in, say, 400 ms and produces the first token along with a KV Cache of, say, 2 GB. The user sees the answer start, so our TTFT is around 400 ms. The 2 GB KV Cache is copied to the decode worker in 20 to 50 ms. The decode worker then produces each token in, say, 20 ms, so the 200 tokens take about 4 seconds. The prefill worker has already moved on to the next user's prompt, and the decode worker is never interrupted by a big prefill.

So, the user gets a quick start (low TTFT) and a smooth flow (low TPOT), both at the same time.

Let me tabulate the differences between co-located serving and disaggregated serving for your better understanding so that you can decide which one to use based on your use case.

| Point                        | Co-located Serving                       | Disaggregated Serving                 |
| ---------------------------- | ---------------------------------------- | ------------------------------------- |
| Where prefill and decode run | Same GPU                                 | Separate prefill and decode workers   |
| Interference between phases  | Yes, prefill stalls decode               | No                                    |
| TTFT and TPOT                | Trade-off, improving one hurts the other | Both can be tuned separately          |
| Scaling                      | Scale both phases together               | Scale each phase independently        |
| KV Cache transfer            | Not needed                               | Needed for every request              |
| Network requirement          | None                                     | Fast interconnect is a must           |
| Complexity                   | Low                                      | High                                  |
| Best for                     | Small scale, single GPU, short prompts   | Large scale, many users, long prompts |

For a small setup, chunked prefill on a single GPU is simpler and good enough. For a large setup, disaggregation is the way to go. Serving systems like SGLang support it out of the box.
