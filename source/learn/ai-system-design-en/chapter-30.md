## AI Agents and Agentic Systems

An **AI Agent** is a system that can take a goal from us, figure out the steps to achieve it, use tools when needed, and keep working until the goal is done. It is not just an LLM that answers one question. It is an LLM wrapped in a loop, with tools and memory, where the LLM is the decision-maker - it decides what action to take next, picks the right tool, reads the result that the loop feeds back, and plans the next move.

In simple words:

**[AI Agent](https://outcomeschool.com/blog/ai-agent) = An LLM + Instructions + Tools + Memory + A loop that runs until the goal is achieved.**

Think of an AI Agent like a new intern on their first day. They do not do the whole job in one go. They read the task, think about what to do first, use a tool (open a file, send a message, run a query), check the result, and decide the next step. They repeat this until the job is done. An AI Agent does the same thing - just faster and without breaks.

A plain LLM gives us one answer and stops. A chatbot gives many answers. An AI Agent talks **and** acts, many times, until the task is done.

### The Five Core Parts

Every AI Agent, no matter how complex, has the same five core parts.

```
+------------------------------------------------+
|                      Loop                      |
|                                                |
|   Instructions --->  +-------+                 |
|                      |       |                 |
|   Memory       --->  |  LLM  | <-----+         |
|                      +-------+       |         |
|                          |           |         |
|                          | pick      | result  |
|                          v           |         |
|                      +-------+       |         |
|                      | Tools | ------+         |
|                      +-------+                 |
+------------------------------------------------+
```

**1. The LLM (the brain).** This is the reasoning engine. It reads the current situation and decides the next action - either pick a tool for the loop to call, or return a final answer. Every meaningful decision in the agent goes through the LLM. The LLM does not call tools itself - it only recommends which tool to use and what inputs to pass. The loop is the one that actually calls the tool.

**2. The Instructions (the system prompt).** This tells the LLM what its job is, what tools it has, and what rules to follow. Without good instructions, the agent is confused.

**3. The Tools (the hands).** These are the actions the agent can take - search, calculate, read files, call APIs, send emails, run code. Each tool has a name, a description, and an input schema.

**4. The [Memory](https://outcomeschool.com/blog/ai-agent-memory).** This is what lets the agent keep track of progress and avoid repeating work. Short-term memory is the conversation history of the current run. Long-term memory is anything we want the agent to remember across runs - user preferences, past decisions, learned facts. We will go deeper on memory in the next section.

**5. The Loop (the runtime).** This is the code that keeps the agent going. Send prompt to LLM. Read the LLM's response. If the LLM picked a tool, run that tool. Feed the result back. Repeat until the LLM says "done." The loop is what makes it an agent, not just a chatbot. The loop is also where tool calls actually happen - the LLM only decides which tool to use.

Going back to the intern analogy - the LLM is the intern's brain, the Instructions are the job description the manager handed over, the Tools are the laptop and email and office systems they can use, the Memory is the notebook where they track progress, and the Loop is the workday itself that keeps them going from one task to the next.

Remove any one of these, and it is no longer an AI Agent.

### How an AI Agent Works End to End

```
   +----------------+
   |  User's Goal   |
   +----------------+
            |
            v
   +----------------+        +-------------+
   |      LLM       |------->|    Tool     |
   |  (decides:     |        +-------------+
   |   pick a tool  |              |
   |   or return    |              v
   |   final answer)|        +-------------+
   |                |<-------| Observation |
   +----------------+        +-------------+
            |
            | when goal is achieved
            v
   +----------------+
   |  Final Answer  |
   +----------------+
```

The goal comes in at the top. The LLM looks at it and decides one of two things - which tool the loop should call next, or the final answer directly. When the LLM picks a tool, the loop runs it and produces an observation, which is fed back to the LLM. The LLM then decides again. This little loop between the LLM, the Tool, and the Observation keeps running until the LLM decides the goal is achieved and returns the final answer.

This loop is also called the [**agent loop**](https://outcomeschool.com/blog/ai-agent-loop) (the think, act, observe cycle), and the code around the LLM that runs it is called the **harness**. We have a detailed blog on [Harness Engineering in AI](https://outcomeschool.com/blog/harness-engineering-in-ai) that explains the harness in depth.

The whole skeleton of an AI Agent looks like this in Python:

```python
async def run_agent(user_goal, tools, max_steps=10):
    messages = [{"role": "user", "content": user_goal}]
    step = 0

    while True:
        # Safety stop: bail out if we hit the step limit
        if step >= max_steps:
            return "Reached step limit without completing the task."
        step += 1

        # Ask the LLM what to do next
        response = await call_llm(messages, tools)

        # If the LLM says "I am done", stop the loop and return the final answer
        if response.is_done:
            return response.final_answer

        # Otherwise, run each tool the LLM picked and feed the result back
        for tool_call in response.tool_calls:
            result = await call_tool(tool_call.name, tool_call.arguments)
            messages.append({
                "role": "tool",
                "name": tool_call.name,
                "content": str(result),
            })
```

That is the entire AI Agent in about 20 lines of Python. A `while` loop, an LLM call inside it, a check for the stop signal, and a tool-call branch that feeds results back. Everything else we add on top - memory, parallel tool calls, retries, logging - is polish around this core loop.

### Types of AI Agents

Not all AI Agents look the same. Most reuse a small set of patterns:

- **[ReAct Agent](https://outcomeschool.com/blog/react-agent):** The agent alternates between Thought, Action, and Observation at every step. The most common pattern.
- **[Plan-and-Execute Agent](https://outcomeschool.com/blog/plan-and-execute-agent):** The agent first creates a complete plan, then executes each step one by one. Good for long tasks.
- **[Reflection Agent](https://outcomeschool.com/blog/reflection-agent):** The agent writes a draft, critiques its own work, and revises. Good when quality matters more than speed.
- **[Agentic RAG](https://outcomeschool.com/blog/agentic-rag):** The agent decides when and how to retrieve documents, then uses them to answer.
- **[Multi-Agent System](https://outcomeschool.com/blog/multi-agent-systems):** Several agents with different roles work together. One researches, another writes, another reviews.
- **[Computer Use / Browser Agent](https://outcomeschool.com/blog/how-do-computer-use-agents-work):** The agent sees a screenshot of the screen, decides where to click and what to type, and drives the mouse and keyboard like a human. Example: [Claude Code](https://outcomeschool.com/blog/how-does-claude-code-work) (Computer Use is now in Claude Code).
- **[Deep Research Agent](https://outcomeschool.com/blog/deep-research-agent):** The agent breaks a big question into smaller questions, searches the web and reads many sources in rounds, reflects to find what is still missing, and writes a long report with citations.

These are not mutually exclusive. A real system often combines patterns - for example, a ReAct agent that uses Agentic RAG for knowledge lookups, with a Reflection step at the end for quality.

### Computer Use and Browser Agents

Now, let's go deeper into computer-use agents. This new class of agents deserves its own note because it changes the system design in several ways.

A regular tool-calling agent talks to APIs. A computer-use agent has no APIs to call. It looks at the screen the way a human does and clicks the same buttons a human would click. This is how it can drive any web app, any desktop app, even systems that have no API at all.

The architecture looks like below:

```
   +---------------+
   |  User's Goal  |
   +---------------+
            |
            v
   +---------------+    screenshot    +-----------------+
   |     LLM       | <--------------- | Browser /       |
   | (vision +     |   click, type    | Desktop / OS    |
   |  reasoning)   | ---------------> |                 |
   +---------------+                  +-----------------+
            |
            v
   +---------------+
   | Final Answer  |
   +---------------+
```

The model sees the screen as an image, decides on a UI action (click at coordinates, type text, scroll), the runtime executes that action, and the next screenshot comes back. Loop until done.

A browser agent is the same idea limited to a web browser. A controller like Playwright drives the browser, and besides screenshots, the agent can also read the page structure (the DOM and the accessibility tree) and act on numbered elements instead of raw coordinates. We have a detailed blog on [How do Browser Agents work?](https://outcomeschool.com/blog/how-do-browser-agents-work) that explains it step by step.

Design implications:

- **Vision-capable model required.** The LLM must be multimodal. We pay image-token costs on every step.
- **Slow.** Each step is one screenshot plus one model decision plus one action. End-to-end tasks take minutes.
- **Sandboxing is critical.** The agent has full keyboard and mouse access. We run it inside a virtual machine or browser sandbox so a misstep cannot damage the host system.
- **[Human-in-the-loop](https://outcomeschool.com/blog/human-in-the-loop-agents) for risky actions.** Before clicking "Pay $1000" or "Delete all", the agent should ask the user.
- **Failure recovery.** UI changes break the agent. We need retries, screenshots saved for debugging, and fallback paths.

Computer-use agents work well for tasks like filling out forms, scraping data from web apps without APIs, navigating legacy enterprise UIs, and running back-office workflows. They replace traditional RPA (Robotic Process Automation) with something far more flexible.

### Common Failure Modes

AI Agents are powerful, but they fail in specific ways:

- **Infinite loops.** Set a hard limit on the number of steps.
- **Wrong tool selection.** Write very clear tool descriptions. Every word in the description matters.
- **Hallucinated actions.** Use native tool-use support from the LLM, and validate inputs before running the tool.
- **Context overflow.** The conversation history grows too large to fit in the model's context window. Summarize older steps or drop stale observations.
- **Premature stopping.** The agent gives up before finishing the task. Make the instructions clear about when the task is truly complete.

Production-grade AI Agents are mostly about handling these failure modes well. Getting a single demo to work is easy. Keeping it stable across thousands of varied real user requests is the hard part.

### AI Orchestration vs AI Agents

Now, the next big question is: do we even need an agent? Many real AI products do not.

[**AI Orchestration**](https://outcomeschool.com/blog/ai-orchestration) **is the process of coordinating multiple AI components, such as LLMs, tools, data sources, and agents, to work together to finish a complex task.** Think of it like a conductor in an orchestra. The conductor decides who plays when, who plays louder, and who stops.

The key difference is who controls the flow. In AI Orchestration, the developer defines the steps, and the LLM does the work inside each step. In an AI Agent, the LLM itself decides what to do next.

Let me tabulate the differences between AI Orchestration and AI Agents for your better understanding.

| Aspect                | AI Orchestration       | AI Agents                   |
| --------------------- | ---------------------- | --------------------------- |
| Who controls the flow | The developer          | The LLM                     |
| Flow type             | Fixed, defined upfront | Dynamic, decided at runtime |
| Predictability        | High                   | Low                         |
| Best for              | Known workflows        | Open-ended tasks            |
| Cost control          | Easier                 | Harder                      |
| Debugging             | Easier                 | Harder                      |

The common orchestration patterns are **Sequential** (step after step), **Parallel** (independent steps at the same time), **Conditional** (a branch based on the output), **Loop** (repeat until a check passes), and **Orchestrator-Worker** (one LLM splits the task and hands pieces to workers). A simple chain of steps like this is also called [Prompt Chaining](https://outcomeschool.com/blog/how-does-prompt-chaining-work), where the output of one prompt becomes the input of the next prompt.

In real systems, we often use both together. We use AI Orchestration for the high-level flow, and an AI Agent inside one of the steps when that step is open-ended. **Start with a fixed workflow. Reach for an agent only when the steps cannot be known in advance.**

### Loop Engineering

When we do use an agent, the loop is where most of the quality comes from. [**Loop Engineering**](https://outcomeschool.com/blog/what-is-loop-engineering) **is the practice of designing the repeating cycle that an AI agent runs, so that the agent keeps making real progress on a task and stops at the right moment with the right result.**

These are the parts of the loop that we, the engineers, must decide:

- **The goal:** A clear statement of what finished means. "Fix the bug" is weak. "The test named `test_login` passes" is strong, because a machine can check it.
- **The step budget:** A maximum number of turns. When the budget runs out, the agent stops and reports honestly that it did not finish.
- **The tools:** A short, sharp list of tools gives a much better loop than a long list of overlapping ones.
- **The observation:** What we paste back after a tool runs. A tool that returns ten thousand lines of output drowns the loop, so we trim it or summarize it.
- **The memory:** What carries forward from turn to turn. Full history is honest but expensive. A running summary is cheap but can lose details.
- **The feedback on failure:** "Error" teaches nothing. "File not found at path `src/mian.py`, did you mean `src/main.py`" lets the agent recover on the very next turn.

Here, we can see why the goal matters so much. AI works best when a machine can check whether the task is done. We have a detailed blog on why [AI is only as good as our definition of done](https://outcomeschool.com/blog/ai-is-only-as-good-as-our-definition-of-done).

In short: **Prompt Engineering fixes what the model hears, Context Engineering fixes what the model knows, and Loop Engineering fixes what the model is allowed to do over time.**

### Graph Engineering

[**Graph Engineering**](https://outcomeschool.com/blog/what-is-graph-engineering) **is the practice of designing an AI system as a graph, where every step of the work is a node and every path from one step to another step is an edge.** A shared **state** travels through the graph, conditional edges take decisions, and cycles let the system do the work again when a check fails.

Let me tabulate the differences between Loop Engineering and Graph Engineering for your better understanding.

| Point                     | Loop Engineering                      | Graph Engineering                          |
| ------------------------- | ------------------------------------- | ------------------------------------------ |
| Who decides the next step | The model decides                     | Our code decides, using the model's output |
| Structure                 | One loop of think and act             | Many nodes joined by edges                 |
| Path on every run         | Different every time                  | Same path for the same situation           |
| Testing                   | Hard, because the path keeps changing | Easy, we can test one node at a time       |
| Best for                  | Open ended and unknown tasks          | Known work with clear stages               |

Frameworks like [LangGraph](https://outcomeschool.com/blog/how-does-langgraph-work) are built exactly on this idea. [LangChain](https://outcomeschool.com/blog/how-does-langchain-work) gives us the building blocks (prompts, chains, retrievers, and output parsers) to connect an LLM with our data and tools.

To learn AI Agents, Agentic AI, Tool Use, Memory, MCP, Subagents, and Multi-Agent Systems with real projects (including building our own AI Agent), check out the [AI and Machine Learning Program](https://outcomeschool.com/program/ai-and-machine-learning) by Outcome School.
