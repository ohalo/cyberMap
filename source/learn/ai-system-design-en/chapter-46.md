## Inference Optimization

Once our model is in production, we still want to make it faster and cheaper. Modern inference servers use a combination of the following techniques. We have a detailed blog on [LLM Inference Optimization](https://outcomeschool.com/blog/llm-inference-optimization) that walks through all of them.

Let me tabulate which technique helps which phase for your better understanding.

| Technique             | Main target                        | What it improves                                       |
| --------------------- | ---------------------------------- | ------------------------------------------------------ |
| KV cache              | Decode                             | Makes decode fast by avoiding recomputation            |
| Continuous batching   | Both phases                        | Throughput (more users served together)                |
| Chunked prefill       | Serving smoothness for other users | Prevents long prefills from stalling ongoing streaming |
| Prefix caching        | Prefill                            | TTFT (skips redundant prompt processing)               |
| Disaggregated serving | Both phases                        | TTFT and TPOT independently, at scale                  |
| Speculative decoding  | Decode                             | TPOT (faster token generation)                         |
| PagedAttention        | KV cache memory                    | Throughput (bigger batches, less waste)                |

When we want a faster first word, we look at the prefill side. When we want faster streaming or more users at once, we look at the decode side.

### Quantization

Models store their weights as 16-bit or 32-bit floating point numbers. [**Model Quantization**](https://outcomeschool.com/blog/how-does-model-quantization-work) compresses these to 8-bit or even 4-bit. The model becomes smaller and faster, with a small drop in quality.

Example: Llama 70B in 16-bit takes 140 GB. In 4-bit it takes only 35 GB. It now fits in a single A100 instead of needing 2.

Quantization also speeds up decode directly. Remember, decode is memory-bandwidth-bound. Smaller weights mean less data to move from memory for every token.

Common quantization formats: INT8, FP8, AWQ, GPTQ, [GGUF](https://outcomeschool.com/blog/how-does-gguf-work).

### Continuous Batching

In a naive setup, the inference server processes requests one by one. The GPU is underused.

In [continuous batching](https://outcomeschool.com/blog/continuous-batching-in-llms), the server processes many requests at the same time, packing them together at every step. As soon as one request finishes, a new one fills its place in the batch. The GPU stays busy.

The difference between a naive batch and continuous batching looks like below:

```
Naive batching (the whole batch waits for the slowest request)

   Step 1:  [ R1  R2  R3  R4 ]    all four generating tokens
   Step 2:  [ R1  R2  R3  R4 ]    R3 finishes its last token
   Step 3:  [ R1  R2  --  R4 ]    R3's slot now wasted
   Step 4:  [ R1  --  --  R4 ]    R2 finishes, slot 2 also wasted
   Step 5:  [ --  --  --  R4 ]    R1 finishes, only R4 remains
   Step 6:  [ R5  R6  R7  R8 ]    R4 finally finishes; new batch starts


Continuous batching (vLLM-style)

   Step 1:  [ R1  R2  R3  R4 ]    all four generating tokens
   Step 2:  [ R1  R2  R3  R4 ]    R3 finishes
   Step 3:  [ R1  R2  R5  R4 ]    R5 fills the slot immediately
   Step 4:  [ R1  R6  R5  R4 ]    R2 finishes -> R6 fills it
   Step 5:  [ R7  R6  R5  R4 ]    R1 finishes -> R7 fills it
            ...                    GPU stays full at every step
```

This is the single biggest win in inference optimization. vLLM is famous because it does continuous batching very well.

### Speculative Decoding

[**Speculative Decoding**](https://outcomeschool.com/blog/speculative-decoding) is a technique where we first guess the next few tokens quickly, and then ask the big model to verify all those guesses in one single run. We use a small fast model (the draft model) to predict the next few tokens, and then the big model (the target model) verifies them in one step. Most of the time, the small model is right, so we save many big-model passes.

Why does this work? Because decode is memory-bandwidth-bound. Checking 4 tokens in one pass costs almost the same as generating 1 token, since the big cost is reading the weights from memory, not the math.

The flow looks like below:

```
Step 1: Small draft model proposes K tokens (fast)

   Draft model -> "The cat sat on"      (K = 4 tokens, cheap)


Step 2: Big model verifies all K tokens in ONE forward pass (in parallel)

   Big model  -> [verify "The"] [verify "cat"] [verify "sat"] [verify "on"]
                     accept        accept        reject         (skip)
                                                   |
                                                   v
                                       Big model's correction: "ran"


Step 3: Keep the accepted prefix + the correction

   Output: "The cat ran"      (3 tokens produced using 1 big-model pass)
```

Here, we can see that 3 tokens were generated using only 1 expensive big-model pass instead of 3. The longer the draft is correct, the bigger the saving.

This makes generation 2x to 3x faster on the same GPU. And with the right acceptance rule (rejection sampling), the output quality stays exactly the same as the big model alone.

There are several ways to make the guesses:

- **Draft model:** A small model from the same family proposes the tokens. The classic approach.
- **[N-gram Speculation](https://outcomeschool.com/blog/n-gram-speculation-in-llms):** No extra model at all. It guesses the next tokens by looking up the text already seen in the prompt. Great for tasks that copy a lot from the input, like code editing, summarization, and RAG.
- **[Medusa](https://outcomeschool.com/blog/decoding-medusa):** Adds several extra heads to the big model itself, each guessing a different future token at once.
- **[EAGLE](https://outcomeschool.com/blog/decoding-eagle):** Drafts at the feature level (the model's internal numbers) instead of the token level, which gives more accurate guesses.

**Note:** Speculative decoding helps most when the GPU has spare compute, which means at low to medium batch sizes. At very high batch sizes, the GPU is already busy, and the gain gets smaller.

### Test-time Compute (Inference-time Scaling)

Now, let's discuss one of the biggest changes in how we make models smarter. Until 2024, the only known lever was to make the model bigger and train it longer. In 2026, we have a second lever: spend more compute _at inference time_, when the model is actually answering a question. This is called **test-time compute** or **inference-time scaling**.

[Large Reasoning Models (LRMs)](https://outcomeschool.com/blog/large-reasoning-models) like OpenAI's o1 and o3, and DeepSeek-R1, were the first to use this at scale. They generate 10x to 100x more tokens per query than a normal chat model, with most of those tokens being hidden "thinking" tokens that the model produces before it answers. The result: dramatically better quality on hard problems (math, code, science) for the same model size.

There are three common patterns:

- **Sequential scaling:** The model thinks step by step, longer and longer, before answering. This is what reasoning models do internally.
- **Parallel scaling:** Run the model multiple times in parallel and pick the best (or vote across them). Good when we can verify the answer (code that passes tests, a math proof).
- **Hybrid scaling:** Combine both. Generate many parallel chains of thought, then pick the most consistent.

The three patterns look like below:

```
Sequential scaling (one long thinking chain)

   Question --> [think... think... think... think...] --> Answer


Parallel scaling (many short chains, vote or pick best)

   Question --+-> [think...] --> Answer 1 --+
              |                              |
              +-> [think...] --> Answer 2 --+--> Pick best / Vote --> Answer
              |                              |
              +-> [think...] --> Answer 3 --+


Hybrid scaling (many long chains, most consistent wins)

   Question --+-> [think long...] --> Answer 1 --+
              |                                   |
              +-> [think long...] --> Answer 2 --+--> Most consistent --> Answer
              |                                   |
              +-> [think long...] --> Answer 3 --+
```

System design implications:

- **Inference demand explodes.** Industry projections put inference demand far above training demand by 2026 (some hardware vendors quote 100x or more). We need to plan GPU capacity around inference, not training.
- **Batching gets harder.** A reasoning request can generate 50,000 output tokens. Mixing it in the same batch as a 200-token chat request kills throughput.
- **Two-tier hardware.** Many teams now run a fast pool for normal chat and a separate pool for reasoning queries.
- **Per-request budgets.** Reasoning quality keeps improving with more thinking, but cost grows linearly. Production systems set a token budget per request and stop the model when it is reached.
- **User experience.** Reasoning latency can be 30 seconds to several minutes. We show "Thinking..." spinners or stream the visible answer once the thinking is done.

The takeaway is simple. The big system design challenge in 2026 is no longer how we scale training. It is how we give each query more thinking time without burning the monthly budget.

### Flash Attention

[Flash Attention](https://outcomeschool.com/blog/decoding-flash-attention) is one of the most important optimizations inside almost every modern LLM today. It computes the **same** attention that Transformers already use, but in a much faster and more memory-efficient way. It does not change the math. It does not change the result. It only changes **how** the attention is computed on the GPU.

Put simply, **Flash Attention is the same attention, computed in a much smarter way on the GPU.**

To understand why this matters, we must first understand GPU memory. A GPU has two types of memory:

- **HBM (High Bandwidth Memory):** Large but slower. It can hold tens of gigabytes, but reading from it is slow compared to compute speed.
- **SRAM (Static RAM):** Small but very fast on-chip memory. Reading from SRAM is roughly 10 to 20 times faster than reading from HBM, but it can only hold a few hundred kilobytes.

Think of HBM as a huge library on another floor, and SRAM as a small desk right in front of us. Walking to the library takes time. Reading on the desk is instant.

Standard attention creates a giant N×N attention score matrix in HBM, where N is the number of tokens. For 4,000 tokens that is 16 million entries, for 100,000 tokens that is 10 billion entries. The same matrix is then read back, written back, and read again as softmax and the V multiplication happen. The GPU is not slow at math - it spends most of its time waiting for data to arrive from slow memory.

Flash Attention says: **why store the giant N×N matrix in HBM at all? Let's compute attention in small blocks (tiling) that fit inside SRAM, and never write the full matrix to HBM.** It uses a clever trick called **online softmax** that computes softmax block by block by tracking a running max and a running sum, with the same final result as standard softmax.

Let's put this into perspective with real numbers for 4,000 tokens:

- **Standard attention:** ~64 million entries moved between HBM and SRAM
- **Flash Attention:** ~17 million entries moved

That is roughly 4 times less data movement, and the gap grows even larger as the sequence grows. Flash Attention is typically **2x to 4x faster** than standard attention for long sequences, with **exactly the same output**. There is no quality loss. This is what makes today's long context windows possible. **Flash Attention 2** and **Flash Attention 3** push this even further with better GPU utilization on modern hardware.

I personally believe that Flash Attention is one of the most elegant pieces of systems engineering in modern AI. It takes the same math, keeps the same result, and still makes everything run much faster on the same hardware. It makes our life easier.

### Mixture of Experts (MoE)

[Mixture of Experts](https://outcomeschool.com/blog/mixture-of-experts) is an architecture trick that lets us build huge models without paying the full inference cost. Many of today's most powerful LLMs - Mixtral, DeepSeek-V3, and several frontier models - use MoE inside.

In simple words:

**Mixture of Experts = Many small expert networks + A router that picks which ones to use.**

Think of it like a hospital. A hospital does not have one doctor who treats every patient. It has many specialists - a heart specialist, a skin specialist, a brain specialist. When a patient walks in, a receptionist (the router) sends them to the right specialist (the expert). The patient does not need to meet every doctor. They only meet the ones who are relevant to their problem.

Inside the Transformer, MoE replaces the [feed-forward](https://outcomeschool.com/blog/feed-forward-networks-in-llms) sub-layer with **many small experts** sitting side by side - 8 experts, 64 experts, or even 128 experts. A tiny **router** network scores all experts for each token and picks the **top-k** (usually top-2). Only the picked experts run. The other experts stay idle for that token.

Here is a simple visual of the router picking experts. Suppose for this token, the router picks **E3** and **E5**:

```
                          Token
                            |
                         Router
                            |
         +------+------+----+----+------+------+
         |      |      |         |      |      |
         v      v      v         v      v      v
        E1     E2   [ E3 ]      E4   [ E5 ]   ... E8
                      |                |
                      v                v
                    Out_3            Out_5
                       \             /
                        \           /
                         \         /
                       Weighted Sum
                         (Combined)
                             |
                             v
                          Output
```

Only the picked experts run. The rest stay idle. The final output is a weighted sum of the picked experts' outputs, where the weights come from the router's scores.

This means a model can have a huge total parameter count but only use a fraction per token. **Mixtral 8x7B** has 8 experts and a total size of about 47 billion parameters, but only about 13 billion are active per token. The model is fast like a 13B model but smart like a 47B model.

For AI System Design, MoE matters because it changes our cost and capacity numbers. We have to plan GPU memory for the **total parameters** (all experts must be loaded into memory), but our compute budget is set by **active parameters** (only the picked experts run per token). So we get the smartness of a very large model while paying the per-token compute of a much smaller one.

### Model Distillation

Now, let's look at a different way to speed things up. So far, we have talked about making the same model run faster. There is another option: replace the big model with a smaller one that has been trained to copy the big one's behavior.

This is called [**knowledge distillation**](https://outcomeschool.com/blog/how-does-knowledge-distillation-work) (or just distillation).

In short, **distillation trains a small "student" model to imitate a big "teacher" model.**

The flow is straightforward. First, we pick a big, expensive teacher model (like GPT-5.5 or Claude Opus 4.8). Then, we feed it lots of prompts and capture both the answers and the soft probabilities. After that, we train a small student model to produce the same outputs on the same inputs. Finally, we deploy the student in production.

The student is much smaller (often 10x to 100x smaller), much cheaper, and much faster. For narrow tasks, the student can match or get very close to the teacher's quality. DeepSeek-R1's distilled variants are a famous recent example - they approached GPT-4-class reasoning on many benchmarks in models small enough to run on a laptop.

Distillation is different from quantization. Quantization keeps the same model and shrinks the precision of its weights. Distillation creates a brand-new, smaller model.

When to use distillation:

- We have a high-volume, narrow task (classification, summarization, extraction).
- Per-token cost of the big model is too high.
- We want to run the model on edge devices.
- We need predictable, low latency.

The catch: distillation only works well for narrow tasks. A small student cannot match a big teacher across the full range of capabilities. If we need general intelligence, stick with the big model.

### Grouped Query Attention (GQA)

In standard [Multi-Head Attention](https://outcomeschool.com/blog/multi-head-attention-in-transformers), each attention head has its own Q, K, and V. This is great for quality, but it makes the KV Cache very large during inference. For a model with 64 heads and a 100,000-token context, the KV Cache becomes huge.

[Grouped Query Attention](https://outcomeschool.com/blog/grouped-query-attention) keeps the same set of Queries, but it makes groups of heads share one Key and one Value. This shrinks the KV Cache by a lot while keeping the quality very close to Multi-Head Attention.

Simply put, **Grouped Query Attention gives near Multi-Head Attention quality with a much smaller KV Cache by having groups of heads share Keys and Values.**

This matters in production because a smaller KV Cache means the same GPU can serve many more concurrent users with long contexts.

Together, these techniques are why modern inference servers can serve 1 million-token contexts with reasonable cost and latency.
