## LLM Routing (Model Routing)

In production AI, we rarely use one single model.

We have many models with different cost, speed, and quality:

- A small model (like Haiku 4.5): cheap, fast, less accurate
- A medium model (like Sonnet 4.6): balanced
- A big model (like Opus 4.8): expensive, slow, most accurate

For every user request, we ask: which model should we use?

This is **model routing**, also called [**LLM Routing**](https://outcomeschool.com/blog/llm-routing).

**LLM Routing is the practice of choosing the right LLM for each user query, instead of sending every query to the same LLM.**

A simple router can decide based on the question:

- "Hi, how are you?" goes to the small model.
- "Write me a long detailed business plan." goes to the big model.

The high-level picture looks like below:

```
                  +----------------+
   user query --> |   LLM Router   |
                  +----------------+
                          |
              +-----------+-----------+
              v           v           v
        +----------+ +----------+ +----------+
        |  Small   | |   Mid    | | Frontier |
        |   LLM    | |   LLM    | |   LLM    |
        +----------+ +----------+ +----------+
```

A model router is just a regular function, a classifier, or a tiny model that runs before the actual LLM call. It can save 50% to 70% of cost without hurting quality much.

**Note:** The router itself must be very fast. A good rule of thumb is to keep the router's own latency under 10 percent of the chosen LLM's latency. If the chosen LLM takes 1 second, the router should add at most 100 ms.

There are five common routing strategies:

- **Rule-based Routing:** Look at keywords, length, or patterns in the query and pick an LLM. Very fast and cheap, but brittle.
- **Classifier-based Routing:** Train a small classifier on past `(query, best-LLM)` pairs. It learns from real data but needs labeled data and retraining.
- **Embedding-based Routing:** Convert the query into an embedding and find the closest reference embedding, one per LLM. No training needed.
- **LLM-as-Router:** Use a small, cheap LLM whose only job is to read the query and pick the target LLM. Very flexible, but adds one extra LLM call.
- **Cascade Routing:** Send the query to the cheapest LLM first. If the answer looks low-confidence, escalate to a bigger LLM.

Cascade routing is the most cost-saving strategy, so let's see it in code:

```python
def cascade(query: str) -> str:
    answer = small_llm(query)
    if is_confident(answer):
        return answer
    answer = mid_llm(query)
    if is_confident(answer):
        return answer
    return frontier_llm(query)
```

Here, each step either returns the answer or escalates to the next LLM. The `is_confident` check can be a self-rating from the LLM, a verifier model, or a simple heuristic like the presence of "I do not know". Another option is the average logprob of the answer tokens, which tells us how sure the LLM was. We have a detailed blog on [What are Log Probabilities (Logprobs) in LLMs?](https://outcomeschool.com/blog/logprobs-in-llms) that explains this. Most queries get solved by the cheapest LLM. The hard queries pay for two or three calls.

Let me tabulate the differences between the routing strategies for your better understanding so that you can decide which one to use based on your use case.

| Strategy         | Speed                | Cost              | Flexibility | Needs Training |
| ---------------- | -------------------- | ----------------- | ----------- | -------------- |
| Rule-based       | Very Fast            | Very Low          | Low         | No             |
| Classifier-based | Fast                 | Low               | Medium      | Yes            |
| Embedding-based  | Fast                 | Low               | Medium      | No             |
| LLM-as-Router    | Medium               | Medium            | High        | No             |
| Cascade          | Slow on hard queries | Lowest on average | High        | No             |

There is no clear winner here. For a small system with a few clear query types, rule-based is enough. For a large product with mixed queries, cascade or LLM-as-router works better.

Common mistakes to avoid:

- **The router is too heavy.** Using a frontier LLM as the router can cost more than it saves.
- **No fallback path.** If the chosen LLM fails or times out, always fall back to another one.
- **Routing on the wrong signal.** "Prove the Riemann hypothesis" is short but hard. "Please summarize this email for me, thanks" is long but easy. Route on intent and difficulty, not just length.
- **No observability.** Log which LLM handled which query, the cost, the latency, and the quality. Without these logs, we cannot tune the router.

**Note:** LLM Routing is not the same as Mixture of Experts. LLM Routing picks one full LLM for a full query, outside the model. Mixture of Experts picks a few expert sub-networks for each token, inside one model. We will see Mixture of Experts later.

Tools like OpenRouter provide model routing as a service.
