## Tool Calling

Tool calling is how the LLM tells us "please call this function for me".

The LLM gets a list of available tools as part of its prompt. Each tool has a **name**, a **description**, and an **input schema**.

Here is what a tool definition looks like in practice:

```json
{
  "name": "web_search",
  "description": "Search the web for pages matching the query. Use this tool when the user asks for current information, news, or anything not available in the model's training data.",
  "input_schema": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "The search query to run."
      },
      "max_results": {
        "type": "integer",
        "description": "Maximum number of results to return. Default is 5."
      }
    },
    "required": ["query"]
  }
}
```

Here, the LLM reads the `name` to identify the tool, the `description` to decide **when** to recommend it, and the `input_schema` to know **what arguments** to pass and in what format. The `description` is the most important field - every word matters, because this is what the LLM uses to pick between tools. A vague description leads to the wrong tool being picked. A precise description leads to the right one.

When the LLM decides to recommend a tool, it returns a structured output that names the tool and gives the arguments. Our code parses this, runs the actual search, and feeds the result back as the next message. It works perfectly.

This is called [**function calling**](https://outcomeschool.com/blog/how-does-function-calling-work-in-llms) or **tool calling**. Both names mean the same thing. It is the foundation of all agentic AI.

**Note:** The LLM never runs the tool itself. It only returns the name of the tool and the arguments. Our code runs the tool. This is an important security boundary, because it means our code can validate every argument and refuse any action before it happens.

In an agentic system, designing good tools is more important than the model choice. Bad tools (vague names, unclear parameters, noisy outputs) make even the smartest model behave badly.
