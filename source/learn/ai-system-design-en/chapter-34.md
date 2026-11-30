## Structured Output

Many times, we do not want free-form text from the LLM. We want a clean JSON object that we can use directly in our code.

Example: We are building a resume parser. We want the LLM to read a resume and return:

```json
{
  "name": "Amit Shekhar",
  "email": "amit@example.com",
  "skills": ["Python", "Go", "Kotlin"],
  "experience_years": 10
}
```

If we just ask the LLM "give me JSON", sometimes it returns proper JSON, sometimes it adds extra text like "Sure, here is the JSON:", and sometimes it returns broken JSON.

To fix this, modern APIs support **structured output** (also called JSON mode or [constrained decoding](https://outcomeschool.com/blog/constrained-decoding)):

- We send the schema we want.
- The inference server forces the model to output only valid JSON that matches the schema.
- We get back a guaranteed-parseable response.

Examples: OpenAI's `response_format` with JSON Schema, Anthropic's tool-use mode, vLLM's guided decoding, Outlines library.

The problem is solved. Now, the next step in our pipeline can trust the JSON without writing fragile parsers.

Structured output is critical when the LLM output goes into the next step of a pipeline. Without it, we have to handle a lot of edge cases.
