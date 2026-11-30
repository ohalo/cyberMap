## Model Context Protocol (MCP)

In the section above, we wrote our own JSON tool definitions and our own loop to call them. That works for a small project. But what if we want our agent to talk to GitHub, Slack, Google Drive, our own database, and 20 other systems? We do not want to write 20 different tool integrations in 20 different ways.

So, here comes **MCP (Model Context Protocol)** to the rescue.

In plain words, [**MCP**](https://outcomeschool.com/blog/what-is-mcp-model-context-protocol) **is a universal standard for connecting AI applications to tools and data sources.**

The popular analogy is: MCP is the **USB-C port for AI**. Just as USB-C is one standard plug that any device can use, MCP is one standard interface that any AI application can use to plug into any tool or data source.

MCP was introduced by Anthropic in late 2024 and has since been adopted by OpenAI, Microsoft, and parts of the Google and AWS stacks. As of 2026, the ecosystem has thousands of MCP servers covering developer tools, business apps, databases, and search.

### How MCP works

MCP has two sides:

- **MCP Server:** A small program that exposes a tool or a data source (a database, a file system, a Slack workspace, a GitHub repo) over the MCP protocol. Anyone can write one.
- **MCP Client:** Inside our AI application (or AI Gateway). It connects to one or more MCP servers and exposes their tools to the LLM in a uniform way.

```
+----------------+        +-------------+        +----------------+
|   AI Agent     |        |             |        | GitHub Server  |
| (MCP Client)   | <----> | MCP         | <----> | (MCP Server)   |
+----------------+        | Standard    |        +----------------+
                          |             |        +----------------+
                          |             | <----> | Slack Server   |
                          |             |        | (MCP Server)   |
                          |             |        +----------------+
                          |             |        +----------------+
                          |             | <----> | Database       |
                          +-------------+        | (MCP Server)   |
                                                 +----------------+
```

When our agent wants to use a tool, it does not care whether the tool talks to GitHub, Slack, or a database. It just speaks MCP. The MCP server on the other side takes care of the actual integration. The problem is solved.

### Why MCP matters for AI System Design

Without MCP, every team writes its own tool layer. With MCP:

- **Reuse:** We can plug into any of the thousands of existing MCP servers without writing integration code.
- **Standard schema:** The tool descriptions, input schemas, and result formats are uniform.
- **Multi-application support:** The same MCP server can be used by Claude, ChatGPT, Cursor, our own agent, and any other MCP client.
- **Security boundary:** MCP servers run as separate processes, often with their own permissions, so we have a clear security boundary between the agent and the actual integration.

### When to use MCP

- We are building an AI agent that needs to talk to many external systems.
- We want our agent to be portable across different LLM providers.
- We want to expose our internal systems to AI agents in a clean way.

### When MCP is overkill

- We are building a small, single-purpose agent with one or two custom tools.
- Our tools are tightly coupled to our business logic and not reusable.

MCP is now the default way to do tool calling in production AI systems. If we are designing a serious AI System Design problem in 2026, mentioning MCP is expected.

**Note:** An MCP server is code that runs with real permissions. We must only connect to MCP servers we trust, give each server the smallest set of permissions it needs, and treat every tool result as untrusted text (we will see why in Prompt Injection).
