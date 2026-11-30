## 工具调用

工具调用是 LLM 告诉我们“请帮我调用这个函数”的方式。

LLM 会把一份可用工具清单作为其提示词的一部分。每个工具都有一个**名称**、一段**描述**和一个**输入模式（input schema）**。

实践中，一个工具定义长这样：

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

这里，LLM 读取 `name` 来识别工具，读取 `description` 来决定**何时**推荐使用它，读取 `input_schema` 来知道**传什么参数**以及用什么格式。`description` 是最重要的字段——每个字都重要，因为 LLM 正是用它来在工具之间做选择。模糊的描述会导致选错工具。精准的描述则会选对。

当 LLM 决定推荐一个工具时，它返回一个结构化输出，指明工具名称并给出参数。我们的代码解析它，运行实际的搜索，并把结果作为下一条消息反馈回来。它工作得非常完美。

这称为 [**function calling（函数调用）**](https://outcomeschool.com/blog/how-does-function-calling-work-in-llms)或 **tool calling（工具调用）**。两个名字意思相同。它是一切智能体式 AI 的基础。

**注意：**LLM 从不自己运行工具。它只返回工具名称和参数。运行工具的是我们的代码。这是一条重要的安全边界，因为这意味着我们的代码可以校验每一个参数，并在任何动作发生之前拒绝它。

在智能体系统中，设计好工具比选择模型更重要。糟糕的工具（名称模糊、参数不清、输出嘈杂）会让最聪明的模型也表现糟糕。

<a id="model-context-protocol-mcp"></a>
