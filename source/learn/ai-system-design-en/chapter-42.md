## Prompt Management

In AI, the prompt decides the behavior. A single word change in the prompt can shift the answer the model produces. So we must treat prompts the same way we treat code:

- Version them in git
- Test them with evals
- Roll out new prompts gradually
- Roll back if quality drops

A prompt management system stores:

- The prompt template
- The version
- The evals that pass on this version
- Which models work with this version

Tools: PromptLayer, Humanloop, LangSmith Prompts, Latitude.

We never hardcode prompts in our application code in production. We pull them from the prompt management system, just like we pull config from a config service.

A few prompt techniques come up again and again in production. [**Chain-of-Thought (CoT) Prompting**](https://outcomeschool.com/blog/how-does-chain-of-thought-prompting-work) asks the model to write out its reasoning steps before giving the final answer, which improves accuracy on multi-step problems but costs more output tokens. [**Self-Consistency Prompting**](https://outcomeschool.com/blog/self-consistency-prompting) asks the same question many times with sampling and picks the final answer that comes up the most, which makes the answer more reliable but costs one full LLM call per reasoning path. [**Tree of Thoughts**](https://outcomeschool.com/blog/how-does-tree-of-thoughts-work) goes one step further: the model explores many reasoning paths, judges each step, and backtracks from the bad ones, which helps on search-like problems but costs many more LLM calls. [**Prompt Chaining**](https://outcomeschool.com/blog/how-does-prompt-chaining-work) breaks one big task into smaller prompts, where the output of one prompt becomes the input of the next, so each step is small, testable, and reliable.

### Programmatic Prompting with DSPy

Now, let's see a different way to write prompts. A new approach is starting to replace hand-written prompts: **DSPy**, a framework from Stanford for programming language models instead of prompting them.

The idea behind DSPy is simple: instead of writing prompts as strings, we describe what we want using a typed **signature** (input fields and output fields), and DSPy compiles that into an actual prompt automatically. We can also let DSPy run an optimizer that tries many prompt variants on our eval set and picks the one with the highest score.

**DSPy lets us compile prompts the way we compile code.**

A small DSPy example, just to get the idea:

```python
import dspy

class AnswerQuestion(dspy.Signature):
    """Answer the user's question based on the context."""
    context: str = dspy.InputField()
    question: str = dspy.InputField()
    answer: str = dspy.OutputField()

qa = dspy.ChainOfThought(AnswerQuestion)
result = qa(context="...", question="What is the refund policy?")
print(result.answer)
```

There is no manually written prompt anywhere. DSPy generates one from the signature, and we can swap the underlying model or run a compiler to improve quality without changing the code.

DSPy is not a replacement for prompt management - it is an alternative way to write the prompt itself. It is especially useful for complex pipelines (multi-step RAG, agents) where hand-tuning every prompt becomes painful.
