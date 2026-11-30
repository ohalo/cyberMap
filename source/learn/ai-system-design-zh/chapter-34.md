## 结构化输出

很多时候，我们并不想要 LLM 给出的自由格式文本。我们想要一个干净的 JSON 对象，可以直接在代码中使用。

示例：我们正在构建一个简历解析器。我们希望 LLM 读取一份简历并返回：

```json
{
  "name": "Amit Shekhar",
  "email": "amit@example.com",
  "skills": ["Python", "Go", "Kotlin"],
  "experience_years": 10
}
```

如果我们只是要求 LLM“给我 JSON”，有时它会返回正确的 JSON，有时会加上额外的文字，比如“当然，这是 JSON：”，而有时它会返回损坏的 JSON。

为了解决这个问题，现代 API 支持**结构化输出（structured output）**（也叫 JSON 模式或[约束解码（constrained decoding）](https://outcomeschool.com/blog/constrained-decoding)）：

- 我们发送我们想要的 schema。
- 推理服务器强制模型只输出符合该 schema 的有效 JSON。
- 我们得到一个保证可解析的响应。

示例：OpenAI 的 `response_format` 配合 JSON Schema、Anthropic 的 tool-use 模式、vLLM 的引导式解码（guided decoding）、Outlines 库。

问题解决了。现在，流水线中的下一步可以信任这个 JSON，而无需编写脆弱的解析器。

当 LLM 的输出会进入流水线的下一步时，结构化输出至关重要。没有它，我们就不得不处理大量的边界情况。

<a id="memory-for-ai-agents"></a>
