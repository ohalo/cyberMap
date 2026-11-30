## Caching in AI

Caching in AI is much richer than caching in regular systems. The basic shape of any cache is the same. On every request, we check the cache first. If the data is there (a **cache hit**), we return it without calling the LLM. If not (a **cache miss**), we call the LLM, store the result in the cache, and return the answer.

```
Cache Hit (data already cached, skip the LLM)

   Client  --->  Server  --->  Cache
                                  |
                                  | (found)
                                  v
   Client  <---  Server  <-----  Cache


Cache Miss (data not in cache, call the LLM and store)

   Client  --->  Server  --->  Cache
                                  |
                                  | (not found)
                                  v
                  Server  --->  LLM
                                  |
                                  v
                  Server  --->  Cache (store for next time)
                                  |
   Client  <---  Server  <--------+
```

The win from caching is the size of the gap between a cache hit and a cache miss. In AI, that gap is huge - a hit costs us a few milliseconds in Redis, a miss costs us a full LLM call (seconds and tokens).

We have four major types of cache.

### KV Cache

This is the most important cache in AI. We have a detailed blog on [KV Cache](https://outcomeschool.com/blog/kv-cache-in-llms) that explains it from the ground up.

When an LLM generates one token at a time, for each new token, the model has to look at all the previous tokens. If we recompute everything from scratch for every new token, it is extremely slow.

Inside the attention layer, every token is converted into a **Query (Q)**, a **Key (K)**, and a **Value (V)**. The current token uses its Query to compare against the Keys of all previous tokens, and then collects the Values from the relevant ones. So at every step, the model needs the Keys and Values of all previous tokens.

Without caching, the model would recompute Key and Value for every previous token at every step. Let's see this with our running example:

- **Step 1:** Input is "I love". Model computes K, V, Q for "I" and "love". Predicts "teaching".
- **Step 2:** Input is "I love teaching". Model recomputes K and V for "I" and "love" (already computed in Step 1) and computes K, V, Q for the new token "teaching". Predicts "AI".
- **Step 3:** Input is "I love teaching AI". Model recomputes K and V for "I", "love", and "teaching" (all already computed) and computes K, V, Q for the new token "AI".

The model is repeating the same work for tokens it has already seen. This is wasted computation.

Do you see the problem? We are paying the GPU to redo work it has already done.

This stored memory is called the [**KV Cache**](https://outcomeschool.com/blog/kv-cache-in-llms). The idea is simple: compute the Key and Value for each token once, store them, and reuse them in every future step.

Think of it like taking notes in a meeting. Every time someone new speaks, instead of asking all the previous speakers to repeat what they said, we simply read from our notes and only listen to the new speaker. The notes are the cache.

To put this into perspective with real numbers - if the model is generating 100 tokens, without KV Cache the total Key and Value computations are `2 + 3 + 4 + ... + 100 = 5,049`. With KV Cache, it is `2 + 1 + 1 + ... + 1 = 101`. That is roughly **50 times fewer computations**. The longer the sequence, the bigger the savings.

We cache only the Keys and Values, not the Queries. During autoregressive generation, the Query is only needed for the **current token** being generated. Once the prediction is done, that Query is no longer needed. But the Key and Value of every past token are needed at **every future step**.

KV Cache makes generation much faster, but it has to sit in memory the entire time the conversation is active. A long conversation can use gigabytes of KV cache. This is why we cannot serve too many long conversations at the same time on the same machine. We have a detailed blog on [How does an LLM use GPU memory?](https://outcomeschool.com/blog/llm-gpu-memory) that explains how the weights, the KV cache, and the overhead add up to the total GPU memory.

To manage the KV Cache memory more efficiently, modern inference servers use **[Paged Attention](https://outcomeschool.com/blog/paged-attention-in-llms)** - the same idea operating systems use to manage memory. Instead of reserving one big block of memory upfront for each request (which wastes a lot of memory because we do not know in advance how long the response will be), Paged Attention allocates small fixed-size **pages** of KV cache as the response grows.

Think of it like a hotel where guests check in but do not know how many nights they will stay. The traditional approach reserves 30 rooms in a row for every guest, even if most stay only 2 nights. Hundreds of rooms sit empty. The paged approach gives guests one room at a time, as needed, wherever a room is available. The hotel keeps a list (the page table) of which rooms belong to which guest. The same idea applies to KV Cache - the system can serve far more users with the same amount of memory.

### KV Cache Compression

Paged Attention stops us from wasting memory. But the KV Cache itself is still huge. Let's see how huge with a model close to Llama 2: 32 layers, 32 attention heads, a Key and a Value of 128 numbers each per head, and each number stored in 2 bytes.

```python
layers = 32
heads = 32
head_dim = 128
bytes_per_number = 2

# Key and Value, so multiply by 2
per_token = 2 * layers * heads * head_dim * bytes_per_number
print(per_token / (1024 * 1024))  # 0.5 MB
```

Here, we are multiplying the number of layers, the number of heads, the size of each head, and the bytes per number. We multiply by 2 because we store both the Key and the Value. So, one token needs 0.5 MB.

A conversation of 4,000 tokens needs 2 GB. A document of 100,000 tokens needs 50 GB - just for the cache of one user. A GPU has 24 GB to 80 GB, and a big part of it is already taken by the model weights. **The KV Cache grows with the length of the text and with the number of users, and it eats the memory of the GPU.**

So, here comes [**KV Cache Compression**](https://outcomeschool.com/blog/kv-cache-compression) to the rescue. **KV Cache Compression is the set of techniques that make the KV Cache smaller while keeping the quality of the model output almost the same.**

Let me tabulate the four main approaches for your better understanding.

|                     | Quantization          | Token Eviction      | Sharing across Heads            | Low-Rank Compression     |
| ------------------- | --------------------- | ------------------- | ------------------------------- | ------------------------ |
| How it saves memory | Fewer bits per number | Fewer tokens stored | Fewer Keys and Values per layer | Smaller vector per token |
| Needs retraining    | No                    | No                  | Yes                             | Yes                      |
| Throws away tokens  | No                    | Yes                 | No                              | No                       |
| Typical saving      | 2x to 4x              | Fixed cache size    | 4x to 8x                        | 10x or more              |
| Quality loss        | Very less             | Depends on the task | Very less                       | Almost none              |
| Example             | KIVI                  | H2O, StreamingLLM   | GQA, MQA                        | MLA (DeepSeek)           |

So, based on our use case:

- If we are running an existing model and want a quick memory saving, use **Quantization** of the cache.
- If we have a very long conversation, or text that keeps coming in without an end, use **Token Eviction** with [Attention Sinks](https://outcomeschool.com/blog/how-do-attention-sinks-work).
- If we need exact recall of everything in a long document, do not use Token Eviction.
- If we are training a new model, use **GQA** or **MLA** in the design from day one.

**Note:** GQA ([Grouped Query Attention](https://outcomeschool.com/blog/grouped-query-attention)) and MQA (Multi-Query Attention) let many attention heads share the same Keys and Values, and MLA (Multi-head Latent Attention) stores a small compressed vector per token instead of the full Keys and Values. We will see GQA in detail in Inference Optimization.

These approaches can be combined. A smaller KV Cache means more users per GPU, longer contexts, and faster decode, and that too without buying a bigger GPU.

### Prompt Cache

Many apps send the same long [system prompt](https://outcomeschool.com/blog/system-prompt) with every request.

Example: A customer support bot has a 3000-token system prompt that explains the rules. Every user message goes with this same system prompt.

Without prompt cache, the inference server processes those 3000 tokens for every single request.

With [prompt cache](https://outcomeschool.com/blog/how-does-prompt-caching-work), the inference server processes the system prompt once and stores the result. For the next request with the same prompt, it reuses the stored result and only processes the new user message.

What is actually stored is the KV Cache of that shared beginning, which is called the **prefix**. This is why prompt caching is also called **prefix caching**, and why it cuts the prefill work and the TTFT. It is like a teacher who writes the same long instructions on the board at the start of every class. Instead of rewriting them each time, the teacher keeps a photo of the board and reuses it.

**Note:** Prompt caching only helps when requests share the exact same beginning. So, we must put the fixed parts (system prompt, tool definitions, long documents) at the start of the prompt, and the changing parts (the user message) at the end.

Both OpenAI and Anthropic support prompt caching. It can cut input cost by up to 90% and reduce TTFT massively. It makes our life easy.

### Semantic Cache

This is unique to AI.

Suppose two users ask:

- "What is the capital of France?"
- "Tell me the capital city of France."

These are different sentences but mean the same thing. In a regular cache, we would call the LLM twice because the input strings are different.

In a [semantic cache](https://outcomeschool.com/blog/how-does-semantic-caching-work), we convert each query into an embedding (a vector). We store the embedding and the response. When a new query comes in, we convert it to an embedding and search for similar embeddings in the cache. If we find a close match, we return the cached response without calling the LLM.

This saves cost and latency.

But here is the catch. "Close enough" is not always "the same". We need to set a **similarity threshold** carefully.

- If we set the threshold too high, like `0.99`, almost nothing matches. Only an exact copy would pass, and we lose most of the benefit.
- If we set the threshold too low, like `0.50`, very different questions start matching. "Capital of France" could wrongly match "Capital of Germany" and return the wrong city.

A value around `0.85` to `0.95` works well for many apps, but the right value depends on our use case. We must test it with real questions from our users and adjust it.

> A high threshold means fewer matches but safer answers. A low threshold means more matches but a higher chance of a wrong answer.

**Note:** Never share a semantic cache across tenants or users when the answer depends on private data. "What is my account balance?" must never be served from someone else's cache entry.

### Embedding Cache

When we build a RAG system (we will see this soon), we convert lots of documents into embeddings. Computing embeddings is itself an expensive operation.

We cache the embeddings of common queries and documents in Redis or any key-value store. The key is the text (or its hash), and the value is the embedding vector. We have a detailed blog on [how an Embedding Cache works](https://outcomeschool.com/blog/how-does-an-embedding-cache-work) that explains how the cache key is built.

**Note:** The cache key must include the name and version of the embedding model too. The same text gives different vectors in different models, so mixing them silently breaks the search.

Next time we see the same text, we read the embedding from cache instead of recomputing it.

In short:

- **KV Cache** speeds up the next-token generation inside one request.
- **Prompt Cache** speeds up repeated long prompts across requests.
- **Semantic Cache** skips the LLM call entirely when a similar question was answered before.
- **Embedding Cache** skips the embedding model when the same text is seen again.
