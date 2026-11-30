## Context Window Management

Every LLM has a maximum [context window](https://outcomeschool.com/blog/context-window). GPT-5.5 has up to 400k tokens. Claude Sonnet 4.6 and Opus 4.8 have up to 1 million tokens. Some models go even further. But all of them are finite.

In production, we hit context limits all the time:

- A long chat conversation grows past the limit.
- A RAG system retrieves too many chunks.
- An agent loop accumulates too many tool results.

But there is a deeper problem. The maximum context window is the size we are _allowed_ to use, not the size we must use.

### Context Rot, Lost in the Middle, and RoPE Decay

As we fill the context with more tokens, three things happen, and they all hurt quality.

**1. Context Rot.** As the number of tokens in the context grows, the model's ability to recall information from anywhere in that context drops. Long-context evaluations (such as **Needle-in-a-Haystack** style tests and the more recent RULER and LongBench benchmarks) show that even models that advertise very long context windows start losing accuracy well before they hit that limit. So a large advertised context does not mean an equally large effective context.

**2. [Lost in the Middle](https://outcomeschool.com/blog/lost-in-the-middle-problem-in-llms).** Research by Liu et al. (2023) showed that models pay the most attention to the start and the end of the context, and the least attention to the middle. If we plot accuracy against the position of the fact, we get a U-shaped curve. So a critical fact placed in the middle of a long context is more likely to be ignored than the same fact placed at the top or bottom. This silently breaks RAG systems that dump 50 chunks into the prompt. The fix is to send less but send the right thing (use a reranker and keep the top few chunks), and to place the most relevant chunks at the start and the end.

**3. RoPE Positional Decay.** Modern LLMs use [**Rotary Position Embedding (RoPE)**](https://outcomeschool.com/blog/math-behind-rope-rotary-position-embedding) to encode the position of each token. RoPE makes the attention score between two tokens depend only on the relative distance between them, and as two tokens get farther apart, their attention tends to decay. Newer models have softened this, but no production model has eliminated it.

The practical implication: where we place information in the prompt matters as much as the information itself. Important context should go at the top of the system prompt or right next to the question, not buried in the middle.

### Context Engineering

Now, let's understand context engineering. Because of these effects, the discipline of [**Context Engineering**](https://outcomeschool.com/blog/context-engineering) has emerged.

**Context Engineering is the practice of designing, organizing, and managing everything that goes into an LLM's context window so that the model can do its task reliably.**

It is the next layer above [prompt engineering](https://outcomeschool.com/blog/prompt-engineering). Prompt engineering is about the wording of one instruction. Context engineering is about everything the model sees: the system prompt, the retrieved chunks, the tool definitions, the tool results, the memory, and the conversation history. Context engineering decides:

- What information to include
- What information to exclude
- Where to place each piece (top, middle, bottom)
- How to summarize or compress older information
- How to structure the context so the model can find what it needs

A useful way to think about this: the context window is a small workspace, and we are the one deciding what goes on it. We choose what to put in, what to leave out, what to put at the top, and what to push to the bottom. The model only sees what we place there.

We need a strategy to manage the context window.

### Truncation

Drop the oldest messages when we are about to overflow. Simple but loses information.

### Summarization

When the conversation is long, summarize the older messages into a shorter summary and put that summary in the prompt. This is what most chat products do.

### Sliding Window

Keep only the last N messages and the system prompt. Forget everything in between. Works for chat where only the recent context matters. The same idea exists inside some models too, where each token only attends to a fixed window of recent tokens. We have a detailed blog on [how Sliding Window Attention works](https://outcomeschool.com/blog/how-does-sliding-window-attention-work).

### Compaction

[**Context compaction**](https://outcomeschool.com/blog/how-does-context-compaction-work) is the technique of shrinking the old conversation into a short summary, so the important facts stay while the context window gets free space again. For agent loops, we also compact tool results that are no longer needed. Keep the question, the decisions, and the important findings. Drop the verbose tool outputs. Good compaction never summarizes away the system instructions, the user's main goal, or the very latest messages. Only the messy middle gets compressed. For example, an hour of a coding agent's work can become a short note like "Goal: fix the login bug. Already changed `auth.py` and `login.py`. Tests are passing." This is how an agent works on a long task for hours without losing the plot.

### Hierarchical Memory

Store the full history in a vector DB and only retrieve relevant parts when needed.

Choosing the right strategy depends on the use case. For chat, summarization works well. For agents, compaction works well. For Q&A, hierarchical memory works well.

To learn how to build an **AI Coding Agent from scratch** and implement different layers of compaction in it, check out the [AI and Machine Learning Program](https://outcomeschool.com/program/ai-and-machine-learning) by Outcome School.
