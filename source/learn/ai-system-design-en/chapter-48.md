## How to Solve Any AI System Design Problem

Now that we have learned all the building blocks, let's see how to put them together to solve any AI System Design problem.

During an AI System Design interview round, we must follow these 8 steps:

1. Requirements
2. AI Objective
3. Data Preparation
4. Architecture Design
5. Model Selection and Prompting
6. Evaluation
7. Deployment and Serving
8. Monitoring

Let's discuss each of these steps in detail, one by one, by taking an example of a Customer Support Chatbot.

**Problem Statement:** Design an AI System for a Customer Support Chatbot of a SaaS company.

### Step 1: Requirements

The main objective of this step is to understand the problem and the requirements clearly.

Before jumping into the solution, it is crucial to fully understand the problem statement, so we need to ask some clarification questions from the interviewer.

The following are some clarification questions for the Customer Support Chatbot:

**Candidate:** What kind of questions will users ask?
**Interviewer:** Mostly product usage, billing, and account-related questions.

**Candidate:** Do we have to support multiple languages?
**Interviewer:** For now, let's consider only one language, English.

**Candidate:** What is the expected scale?
**Interviewer:** 100k users, 50k chats per day, around 5 messages per chat.

**Candidate:** What is the latency expectation?
**Interviewer:** First token should appear in under 1 second.

**Candidate:** What is the monthly budget?
**Interviewer:** $5000 per month.

**Candidate:** Do we have access to the company's documentation?
**Interviewer:** Yes, we have a help center with around 500 articles.

**Candidate:** Should the bot only answer questions, or also take actions like canceling a subscription?
**Interviewer:** For now, only answer questions. No actions.

**Candidate:** What should the bot do when it does not know the answer?
**Interviewer:** Escalate to a human support agent.

**Candidate:** Do we have access to past conversations between users and human agents?
**Interviewer:** Yes, we have 1 year of past chat conversations.

So, now we have a clear picture. The next step is to define the AI Objective.

### Step 2: AI Objective

In this step, we need to define the AI Objective.

For our example, the objective of the Customer Support Chatbot is to give a grounded answer to the user's question based on the company's help center, or escalate to a human agent if the bot is not confident.

- **Input:** A user question and the conversation history.
- **Output:** A grounded answer based on the company's help center, or an "escalate to human" signal.

This is a Q&A problem on private data. So the right pattern is RAG (Retrieval Augmented Generation).

The next step is Data Preparation.

### Step 3: Data Preparation

Here, we discuss the data we need and any data cleaning we have to do.

For our example, we will have the following:

- **Help center articles:** 500 articles, around 200k words. This is the main source of truth. We will index these in a vector DB.
- **Past chat conversations:** 1 year of human support chats. Used for evaluation (to test if the bot answers correctly) and for finding common questions.
- **User and account data:** Pulled from the main DB. Used to personalize answers like "Your current plan is...".
- **Eval set:** 200 hand-picked questions with expected answers. Used to test the system every time we change something.

We also do data cleaning:

- Remove old, deprecated articles.
- Strip HTML, ads, and navigation from articles.
- Normalize formatting and headings.
- Remove personally identifiable information (PII) from past conversations before using them.

The next step is Architecture Design.

### Step 4: Architecture Design

This step is the heart of the discussion.

For our Customer Support Chatbot, the architecture looks like below:

```
User -> Backend -> Embedding Model -> Vector DB (top 50 chunks)
                                              |
                                              v
                                      Reranker (top 5 chunks)
                                              |
                                              v
                          LLM (system prompt + chunks + question)
                                              |
                                              v
                                       Streamed Response
```

Components:

- **Chunker:** Recursive chunking with 500 tokens per chunk and 50 tokens overlap.
- **Embedding Model:** A small, fast embedding model.
- **Vector DB:** PostgreSQL with pgvector. We do not need a dedicated vector DB at this scale.
- **Hybrid Search:** Combine vector search with BM25 keyword search.
- **Reranker:** Cohere Rerank or BGE Reranker to pick the top 5 from top 50.
- **LLM:** A small chat model for most queries. Route harder queries to a bigger model using model routing.
- **Caching:** Prompt cache for the system prompt. Semantic cache for repeated questions.
- **Streaming:** SSE for the chat UI.
- **Storage:** PostgreSQL for users, conversations, and feedback. pgvector for embeddings.
- **Async:** No long-running tasks here. Everything is real-time.

It is time to discuss the Model Selection and Prompting.

### Step 5: Model Selection and Prompting

Here, we pick the LLM, the embedding model, and the reranker. We also write the system prompt.

Model picks:

- **Main chat model:** Haiku 4.5 (cheap and fast). Good enough for 90% of queries.
- **Fallback chat model:** Sonnet 4.6 for hard queries (when the main model says "I do not know").
- **Embedding model:** A small, cheap model. We do not need the biggest embedding model for this scale.
- **Reranker:** Cohere Rerank.

System prompt template:

```
You are a customer support assistant for [Company].
Use only the context below to answer the user's question.
If the context does not have the answer, reply with
"I do not know" and suggest the user contact human support.
Do not make up facts.

Context:
{chunks}

Question:
{user_question}
```

Prompt-engineering choices:

- "Use only the context" forces grounding, which reduces hallucinations.
- "If the context does not have the answer, reply with 'I do not know'" reduces made-up answers and triggers escalation.
- The system prompt is constant across all requests, so we use prompt caching on it.

The next step is Evaluation.

### Step 6: Evaluation

Before going live, we test the system on our eval set of 200 hand-picked questions.

Eval techniques used:

- **LLM-as-a-judge:** Compare the bot's answer with the expected answer using a stronger model.
- **Faithfulness check:** Use Ragas to check if the answer is grounded in the retrieved context.
- **Refusal accuracy:** How often does the bot say "I do not know" when it should know? How often does it answer when it should refuse?
- **Retrieval quality:** Are the top 5 chunks actually the right ones for the question?
- **Human eval:** A support agent reviews 50 random conversations every week.

We run these evals every time we change the prompt, the model, the chunking strategy, or the retrieval pipeline. Without evals, we cannot tell if a change is an improvement or a regression.

Now, it is time to discuss the Deployment and Serving.

### Step 7: Deployment and Serving

Now we ship the system.

- **Inference:** Use the model API. No self-hosted GPU at this scale. Auto scaling is handled by the provider.
- **API Gateway:** A single endpoint for the chat. Rate limiting per user (50 messages per day, 10000 tokens per minute).
- **Streaming:** SSE with long timeouts on the load balancer (we configured 5 minutes timeout instead of the default 30 seconds).
- **Fallback:** If the primary model is down, switch to a secondary model automatically.
- **Guardrails:** Input guardrail blocks PII and prompt injection. Output guardrail checks for off-topic answers and PII leakage.
- **Privacy:** Never log full prompts and responses in production logs (we redact PII first).
- **Rollout:** Deploy to 10% of users first as a canary. Watch the metrics. Roll out to 100% only if quality holds.

The final step is Monitoring.

### Step 8: Monitoring

Once the system is live, we cannot just walk away. We monitor it continuously.

We track:

- **Latency:** TTFT, total response time, tokens per second.
- **Cost:** Tokens per user, cost per day, cost per feature.
- **Quality:** Thumbs-up and thumbs-down feedback from users. Escalation rate. Faithfulness scores from sampled conversations.
- **Errors:** API timeouts, empty responses, broken streams, retries.
- **Cache hit rate:** Prompt cache hit rate, semantic cache hit rate.
- **Drift:** Are user questions changing over time? Are the help center articles drifting from reality?
- **Tool / Retrieval health:** Is hybrid search returning relevant chunks? Is the reranker improving things?

We set alerts on:

- Daily cost goes above $200.
- Average latency goes above 3 seconds.
- User satisfaction (thumbs-up rate) drops below 80%.
- Faithfulness score drops below 90%.
- Escalation rate rises above a threshold (which means the bot is suddenly refusing more answers).

If any alert fires, we investigate the issue, fix it, and re-run the evals before deploying the fix.

This is how we monitor an AI system in production.

**Note:** Do not over-engineer. Start with the simplest design that works (a single LLM call), and add complexity only when needed. We can always add a vector DB later. We can always add an agent later. Premature complexity is the most common mistake.

If we follow these 8 steps, we can design any AI system from scratch, both in an interview and in real production.
