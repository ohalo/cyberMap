## Memory for AI Agents

An LLM by itself is **stateless**. Every time we call it, it is like talking to someone who has never met us before. **[AI Agent Memory](https://outcomeschool.com/blog/ai-agent-memory)** is everything we build around the LLM to give it the feeling of remembering. The LLM does not actually remember. The agent remembers on its behalf.

Put plainly, **[Memory](https://outcomeschool.com/blog/ai-agent-memory) is the system that lets a stateless LLM act like it remembers across turns, sessions, and users.**

### The Memory Stack

AI Agent Memory is not a single thing. It is a stack of layers, each with a different lifespan and purpose.

```
+--------------------------------------------+
|              AI Agent Memory               |
|                                            |
|  Layer 1: Context Window (in the prompt)   |
|     - In the current prompt                |
|     - Lost when context overflows          |
|                                            |
|  Layer 2: Short-Term Memory (session)      |
|     - Scratchpad, current task state       |
|     - Lost when the session ends           |
|                                            |
|  Layer 3: Long-Term Memory (persistent)    |
|     - Facts about the user                 |
|     - Past conversations                   |
|     - Learned preferences                  |
|                                            |
|  Layer 4: External Knowledge (tools/RAG)   |
|     - Documents, databases, APIs           |
|     - Queried, not maintained by agent     |
+--------------------------------------------+
```

**Layer 1 - Context Window.** This is the text the LLM sees in a single call. It is the fastest memory because the LLM reads it directly. But it is also the smallest. Once it is full, older messages have to be dropped or summarized.

**Layer 2 - Short-Term Memory.** This is the scratchpad the agent uses during one task or session. It holds the plan, the current step, and the intermediate results. When the session ends, this memory is usually gone.

**Layer 3 - Long-Term Memory.** This is the persistent memory that survives across conversations and sessions. It stores user facts, preferences, past conversation summaries, and learned behaviors. This is what makes the agent feel like it "knows" the user. Within Long-Term Memory, there are further sub-types - **episodic** (past experiences), **semantic** (facts and concepts), and **procedural** (how to do things).

**Layer 4 - External Knowledge.** This is everything the agent can query but does not maintain - documents, databases, APIs, the web. The agent reads from these sources but does not write back to them as its own memory.

All four layers work together. The context window is the LLM's desk. Short-term memory is the notepad next to the desk. Long-term memory is the personal diary in the drawer. External knowledge is the library across the street. We want to keep our desk clean, our notepad organized, our diary trustworthy, and the library indexed.

### The Four Core Operations

No matter how many layers we have, every memory system does only four things:

**1. Write.** Save new information. After the user says "I prefer code in Go", we write "preferred language: Go" to long-term memory.

**2. Read.** Pull relevant information back when needed. This is usually the hardest part. We do not want everything, only what matters right now.

**3. Update.** Modify existing memories when new information contradicts them. If the user's favorite language was Python last month and is now Go, the memory must be updated.

**4. Forget.** Remove memories that are stale, wrong, or no longer relevant. Without forgetting, the memory store grows forever and retrieval gets worse.

**Memory System = Write + Read + Update + Forget.**

If any one of these is broken, the whole memory system breaks.

### How Memory Flows at Runtime

```
                   User Message
                        |
                        v
          +----------------------------+
          |        READ Memory         |
          |  - Long-Term (user facts,  |
          |    preferences, summaries) |
          |  - Short-Term (plan,       |
          |    recent steps)           |
          +-------------+--------------+
                        |
                        v
          +----------------------------+
          |       Build Prompt         |
          |  (system prompt +          |
          |   retrieved memories +     |
          |   user message)            |
          +-------------+--------------+
                        |
                        v
          +----------------------------+    +---------------------+
          |            LLM             |<-->| External Knowledge  |
          |    (reasons, replies)      |    | (tools, RAG, APIs)  |
          +-------------+--------------+    +---------------------+
                        |
                        v
          +----------------------------+
          |        WRITE Memory        |
          |  - Short-Term (new step)   |
          |  - Long-Term (if worth     |
          |    keeping)                |
          +-------------+--------------+
                        |
                        v
                     Response
```

The same flow in plain words: on every turn, the agent retrieves relevant memories, builds the prompt, calls the LLM (which may recommend a tool that the loop then runs), writes new memories, and responds. **Read -> Build prompt -> Respond -> Write, on every turn.**

The best way to learn this is by taking an example.

**User turn 1:** "My name is Priya and I code in Go."

- Long-term memory is empty. Nothing to retrieve.
- The LLM responds: "Nice to meet you, Priya."
- The agent writes to long-term memory: "User's name is Priya. Preferred language: Go."

**User turn 2 (a week later):** "Help me write a function that reverses a string."

- The agent searches long-term memory. It retrieves: "Priya, prefers Go."
- The prompt becomes: System prompt + "User is Priya, prefers Go" + "Help me write a function that reverses a string."
- The LLM responds with a Go function, addressed to Priya.

The second turn feels personal even though it happened a week later. The LLM itself remembers nothing. The agent did all the remembering for it.

This is exactly how ChatGPT feels personal across chats. We have a detailed blog on [How does ChatGPT remember you?](https://outcomeschool.com/blog/how-does-chatgpt-remember-you).

### What to Store and What Not to Store

One of the biggest mistakes is storing too much.

**Store this:**

- Stable user facts (name, role, language, timezone).
- Strong preferences (prefers short answers, wants code in Python).
- Outcomes of past tasks (what worked, what failed).
- Decisions that shape future work (architecture choices, policies, constraints).

**Do not store this:**

- Every single message. The context window already has the live conversation.
- Low-signal chit-chat ("hi", "thanks", "ok").
- Temporary state that is already in short-term memory.
- Sensitive data we do not have consent to keep.

In simple words:

**Store what will matter next week. Skip what only matters for the next minute.**

Tools like Mem0, Letta (formerly MemGPT), and Zep are built specifically to manage agent memory.
