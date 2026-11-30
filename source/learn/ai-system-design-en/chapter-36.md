## Multi-Agent Systems

Sometimes a single agent is not enough. The task is too big, the system prompt grows too long, or the tool count becomes hard to manage. Then we move to a **[Multi-Agent System](https://outcomeschool.com/blog/multi-agent-systems)** - a group of LLM-driven agents, each with its own role, that work together on a shared task.

In simple words:

**Multi-Agent System = Specialized Agents + A Way to Communicate + A Way to Coordinate.**

Think of a Multi-Agent System like a movie production crew. The director decides what to shoot. The cinematographer handles the camera. The actors perform. The editor puts it all together. No one person does everything. Each specialist owns their piece. The movie that comes out is something no single person could have made alone.

A single agent is a solo chef. A multi-agent system is the full restaurant - kitchen, dining room, host, and all.

### The Three Pillars

Every multi-agent system rests on three pillars. Remove any one, and it falls apart.

**Pillar 1: Specialization.** Each agent has a focused role. One agent is the researcher. Another is the writer. Another is the reviewer. This keeps each agent's system prompt small. The tool set stays relevant. The behavior stays reliable.

**Pillar 2: Communication.** Agents must be able to share information. We do this through messages, shared memory, or structured handoffs. Without communication, the agents cannot build on each other's work. We have a detailed blog on [how AI Agents communicate](https://outcomeschool.com/blog/how-ai-agents-communicate) that explains the message format and the protocols.

**Pillar 3: Coordination.** Someone has to decide who goes next. Someone has to decide when the task is done. This can be a dedicated orchestrator agent, a fixed workflow, or a set of routing rules.

### Common Agent Roles

Most multi-agent systems reuse a small set of roles:

- **Orchestrator:** Receives the user request, breaks it into subtasks, delegates them, and combines the results.
- **Worker:** A specialist agent that does one kind of task well (researcher, writer, coder, data analyst).
- **Router:** Looks at a request and decides which worker should handle it.
- **Planner:** Produces a step-by-step plan that the workers then execute.
- **Critic or Reviewer:** Checks another agent's output for quality, safety, or correctness.
- **Tool Specialist:** Owns the prompting strategy and schema knowledge for a specific tool or data source (for example, a "database agent" that knows the schema deeply and writes good SQL).

### A Concrete Example: Customer Support

Suppose we want a system that handles customer support emails. We can split the work across four agents:

- The **Orchestrator** receives a customer email like "I want a refund for my last order, it arrived damaged".
- It hands off the lookup to a **Researcher Worker** that pulls the order details, the return policy, and the customer's account history.
- It hands the gathered notes to a **Writer Worker** that drafts a personalized reply.
- It hands the draft to a **Critic** that checks for tone, accuracy, and policy compliance, and sends it back for revisions if needed.
- Once the Critic approves, the Orchestrator sends the final reply to the customer.

```
Customer Email
    |
    v
Orchestrator
    |
    v
Researcher --> notes
    |
    v
Writer --> draft
    |
    v
Critic --> approve or revise
    |
    v
Final Reply
```

Four agents, each with one job. The Researcher does not know about writing replies. The Writer does not know about looking up customer data. The Critic does not know about drafting from scratch. Each agent has a small, focused system prompt. A single agent trying to juggle all four jobs would be less reliable.

### Coordination Patterns

There are five common patterns for how agents run.

```
Sequential:    A -> B -> C -> D

Parallel:      Request
                 |
             +---+---+
             |   |   |
             A   B   C
             |   |   |
             +---+---+
                 |
              Merge -> Response

Router:        Request -> Router -> (A or B or C)

Hierarchical:       Orchestrator
                    /     |     \
                   A      B      C

Graph:          A <--> B
                ^      ^
                v      v
                C <--> D
                (any agent can call any other)
```

- **Sequential:** Agents run one after another. Each agent builds on the previous one's output. Simple. Easy to debug. Slow if the steps could run in parallel.
- **Parallel:** Multiple agents work at the same time on independent subtasks. Results are merged at the end. Fast - but only when the subtasks are truly independent.
- **Router:** A router agent picks which worker handles each request. Good when requests fall into a few distinct categories.
- **Hierarchical:** An orchestrator delegates to workers, who can themselves delegate to sub-workers. Looks very much like how a real company org chart works.
- **Graph or Network:** Any agent can call any other based on the task at hand. Maximum flexibility - but harder to debug.

These patterns range from fixed workflows on one end (Sequential, Parallel) to fully dynamic agent-driven control on the other (Graph). Most systems sit somewhere in the middle.

### AI SubAgents

The most common form of the hierarchical pattern in real products is the SubAgent.

**An [AI SubAgent](https://outcomeschool.com/blog/ai-subagents) is a smaller, specialized agent that works under a main agent to handle a specific part of a larger task.**

In simple words, the main agent is like a manager, and the SubAgents are like team members. Let's say a main agent helps us plan a trip. It can call one SubAgent to find flights, another to find hotels, another to build the itinerary, and another to check the weather. Each one is focused on one job and does that job very well.

We need SubAgents for four reasons:

- **Context overload:** A single agent handling every step fills its context window quickly and starts forgetting earlier steps. Each SubAgent works in its own fresh context and returns only a short result.
- **Focus:** A SubAgent with only a few tools makes better decisions than one agent with many tools.
- **Reusability:** A "web search SubAgent" can be reused by a research agent, a news agent, and a shopping agent.
- **Parallel work:** While one SubAgent finds flights, another checks hotels.

The flow is simple. The main agent breaks the task into pieces, sends each piece to the matching SubAgent, each SubAgent runs its own loop with its own tools and budget, and the main agent combines the results into the final answer.

**Note:** A SubAgent can call another SubAgent, which gives us a tree-like structure. This is very powerful but must be used carefully to avoid deep, costly chains.

### Trade-offs

Multi-agent systems are more powerful for complex tasks, but they cost more in latency, tokens, and debugging effort. Common mistakes include agents talking too much without making progress, error propagation across agents, and runaway critic loops that never converge.

Let me tabulate the differences between a Single Agent and a Multi-Agent System for your better understanding so that you can decide which one to use based on your use case.

| Property                 | Single Agent                                  | Multi-Agent System                           |
| ------------------------ | --------------------------------------------- | -------------------------------------------- |
| Complexity               | Low                                           | High                                         |
| System prompt            | One, can get long                             | Many, each focused                           |
| Tool count per agent     | All tools on one                              | Split across agents                          |
| Parallelism              | Limited (parallel tool calls within one turn) | Natural for independent agent work           |
| Debugging                | Easier (one loop)                             | Harder (many loops, handoffs)                |
| Latency                  | Lower for simple tasks                        | Higher with handoffs, lower with parallelism |
| Cost                     | Lower                                         | Higher                                       |
| Quality on complex tasks | Can degrade as tools grow                     | Scales better with specialization            |
| Failure modes            | Fails as a unit                               | Partial failure or cascading errors          |
| Best for                 | Short, focused tasks                          | Complex, multi-skill tasks                   |

The rule of thumb is simple: **start with a single agent. Move to multi-agent only when the single agent clearly cannot do the job. When we do, add the smallest number of agents that solves the problem.**

Frameworks like LangGraph and AutoGen handle much of the wiring, so we do not have to build the orchestration layer from scratch.

### A2A (Agent2Agent Protocol)

Now, let's see what happens when agents cross organizational boundaries. When all our agents live in the same codebase and use the same framework, communication is easy. But what if our agents are built by different teams, in different frameworks, by different vendors? How do they talk to each other?

So, here comes **A2A (Agent2Agent Protocol)** to the rescue. A2A is an open standard introduced by Google in 2025 (now under the Linux Foundation) for cross-vendor agent communication. More than 50 companies (Atlassian, Cohere, Salesforce, SAP, Workday, etc.) support it.

Simply put, **A2A is a standard way for one agent to talk to another agent, even if they are built by different teams or vendors.**

A2A treats other agents as **black-box agents**: each agent exposes what it can do, but does not reveal its internal logic, prompts, or tools. This is like calling a REST API for a service we did not write - we just know what the service does and how to talk to it.

### How A2A works

Each A2A agent publishes an **Agent Card**, which is a small JSON document describing:

- The agent's name and description
- The skills it offers (with input and output schemas)
- The endpoint to connect to
- The authentication and streaming modes it supports

Other agents discover the Agent Card, decide if this agent is the right one for the task, and then send a request using **JSON-RPC over HTTP** (a simple way to call a function on another machine by sending a small JSON message that names the function and its arguments).

A2A supports three interaction modes:

- **Synchronous request and response:** For quick tasks.
- **Streaming (SSE):** For long-running tasks where partial results stream back.
- **Asynchronous push notifications:** For tasks that take minutes or hours and call us back when done.

### How MCP and A2A fit together

This is the question that comes up most often, so let's address it.

- **MCP** is for connecting an agent to **tools and data sources** (databases, APIs, file systems).
- **A2A** is for connecting an agent to **other agents** as peers.

Both are open standards. They are complementary, not competing.

A modern AI System Design often uses both: MCP for the tools layer, A2A for the multi-agent layer.

```
+---------+    A2A    +---------+    A2A    +---------+
| Agent A | <-------> | Agent B | <-------> | Agent C |
+---------+           +---------+           +---------+
     |                     |                     |
     | MCP                 | MCP                 | MCP
     v                     v                     v
+---------+           +---------+           +---------+
| Tools/  |           | Tools/  |           | Tools/  |
| Data    |           | Data    |           | Data    |
+---------+           +---------+           +---------+
```

Each agent uses MCP to talk to its own tools. The agents use A2A to talk to each other.

For most internal multi-agent systems (where all agents are in the same codebase), we do not need A2A. We need it when agents cross organizational or framework boundaries.
