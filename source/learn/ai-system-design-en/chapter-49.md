## Real-World AI System Case Studies

Now, let's see how the building blocks from this guide come together in real products that we use every day.

### Case Study 1: How Claude Code Works

[Claude Code](https://outcomeschool.com/blog/how-does-claude-code-work) is a coding agent from Anthropic that runs in the terminal. We give it a task in plain English, and it completes the task by reading our code, editing files, running commands, and checking its own work.

Its heart is the agent loop with three phases:

```
              +------------------+
              |   Your request   |
              +------------------+
                       |
                       v
              +------------------+
    +-------->|  Gather context  |
    |         +------------------+
    |                  |
    |                  v
    |         +------------------+
    |         |   Take action    |
    |         +------------------+
    |                  |
    |                  v
    |         +------------------+
    |         |  Verify results  |
    |         +------------------+
    |                  |
    +---- not done ----+
                       | done
                       v
              +------------------+
              |  Task complete   |
              +------------------+
```

Here, we can see the building blocks from this guide:

- **Agent loop and harness:** Gather context, take action, verify results, and repeat until done.
- **Tool calling:** Tools to search files, read files, edit files, and run commands give it eyes and hands.
- **Verification:** It runs the tests or the program to check if the change actually works. A test that passes is a machine-checkable definition of done.
- **Memory:** A `CLAUDE.md` file holds the project memory that is loaded into every session.
- **Guardrails:** Permissions decide which actions need our approval before they run.
- **SubAgents:** Big searches run in a SubAgent with its own context, so the main context stays clean.
- **Context compaction:** Long sessions are summarized so the agent can keep working for hours.
- **Agent Skills and MCP:** Skills give it our way of working, and MCP connects it to outside tools.

### Case Study 2: How Cursor Works

[Cursor](https://outcomeschool.com/blog/how-does-cursor-work) is a code editor with an AI brain on top. It is a great example of RAG and model routing working together.

- **RAG over our codebase:** Cursor breaks our code into chunks (like one function each), turns each chunk into an embedding, and stores them in a vector database. When we ask "Where do we check the user's password?", it searches by meaning and sends the matching code to the LLM.
- **Model routing by job:** It uses different models for different jobs.

| Job                 | Model used                | Why                                                             |
| ------------------- | ------------------------- | --------------------------------------------------------------- |
| Tab autocomplete    | A small, fast model       | The suggestion must appear instantly while we type.             |
| Chat and Agent      | A big, smart model        | The hard thinking and code writing need the smartest model.     |
| Applying the change | A small, fast Apply model | Merging a described change into a file is a simple, quick task. |

Here, we can see that each model has one clear job. The big model does the deep thinking. The small models handle the quick tasks. This mix makes the product both smart and fast.

### Case Study 3: Design a Real-Time Voice AI Agent

A voice agent that answers support calls is one of the most asked AI System Design problems today. It combines streaming, orchestration, tool calling, latency budgets, and telephony in one system.

```
   User (Phone / Mobile App / Browser)
                 |
                 |  audio stream in both directions
                 |  (SIP/RTP for phone, WebRTC for app and browser)
                 v
   +-----------------------------------+
   |        Media Gateway (Edge)       |
   |  handles call setup, codecs,      |
   |  echo cancellation, jitter buffer |
   +-----------------------------------+
                 |
                 |  clean audio chunks (20 ms each)
                 v
   +-----------------------------------+
   |    Voice Agent Orchestrator       |
   |     (one session per call)        |
   |                                   |
   |  Voice Activity Detection (VAD)   |
   |  Turn Detection                   |
   |  Speech-to-Text (streaming)   --> |---> STT Service (GPU)
   |  LLM + Tools (streaming)      --> |---> LLM Service (GPU)
   |  Text-to-Speech (streaming)   --> |---> TTS Service (GPU)
   |  Interruption Handling            |
   +-----------------------------------+
          |                  |
          v                  v
   +--------------+   +---------------------------+
   | Tools / APIs |   | Storage                   |
   | (order DB,   |   | (recordings, transcripts, |
   |  booking,    |   |  logs, metrics)           |
   |  CRM, etc.)  |   +---------------------------+
   +--------------+
```

Here, the **Media Gateway** is the entry point that talks to the phone network or the app and cleans the audio. The **Voice Agent Orchestrator** is the heart of the system, with one session per call. It decides when the user has finished speaking, streams audio to STT, text to the LLM, the reply to TTS, and handles interruptions. The STT, LLM, and TTS services run on GPUs and are shared by many calls.

For the scale, let's say we get 1 million calls per day with an average length of 5 minutes. That is around 12 calls per second, and at any moment around 12 x 300 = 3,600 calls are going on. At peak, we can assume 3 times that, around 10,000 concurrent calls, and each one needs a streaming STT session, an LLM session, and a streaming TTS session. So, the cost is mainly GPU cost, which is why we use small and fast models wherever possible.

The complete design is in our detailed blog on [how to Design a Real-Time Voice AI Agent](https://outcomeschool.com/blog/design-a-real-time-voice-ai-agent).
