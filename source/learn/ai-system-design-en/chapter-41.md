## Evaluation Pipeline

In regular software, we run unit tests. They are deterministic. Same input, same output.

In AI, we cannot do that. The same prompt can give different outputs. So we run **evals** (evaluations).

[**LLM Evaluation**](https://outcomeschool.com/blog/llm-evaluation) **is the process of measuring how well a Large Language Model performs on the tasks we expect it to do.**

An eval is a test that:

- Runs a prompt against the model
- Scores the output against an expected answer or some quality metric

Types of evals:

- **Exact match:** For fact-based questions where the answer is known.
- **[LLM-as-a-judge](https://outcomeschool.com/blog/llm-as-a-judge):** We use a stronger LLM to grade the output of our LLM.
- **Human eval:** A human reads the output and rates it. Slow but most reliable.
- **Code-based eval:** For code generation, run the generated code and check if tests pass.

We run evals:

- Every time we change the prompt
- Every time we change the model
- Every time we change the system architecture

Without evals, we are flying blind. A change that "feels" better can actually make things worse for some user segment.

Tools: OpenAI Evals, Promptfoo, Braintrust, Ragas (specifically for RAG).

### LLM as a Judge

Human eval is the most reliable, but it is slow and expensive. Exact match does not work for open-ended answers like a summary or a support reply. So, here comes [**LLM as a Judge**](https://outcomeschool.com/blog/llm-as-a-judge) to the rescue. **LLM as a Judge is a technique where we use a large language model to evaluate the output of another large language model.**

There are four common types:

- **Single answer scoring:** The judge rates one answer on a scale, like 1 to 5. Useful to track quality over time.
- **Pairwise comparison:** The judge picks the better of two answers. Useful to compare two models or two prompts.
- **Reference-based evaluation:** The judge compares the answer with a known correct answer.
- **Rubric-based evaluation:** The judge gives a separate score for each criterion, like accuracy, helpfulness, clarity, and tone. This is the most common type in production today.

But, here is the catch. The judge has biases, and we must handle them:

- **Position bias:** In pairwise comparison, the judge often prefers the answer that comes first. We swap the order, run twice, and average.
- **Verbosity bias:** The judge often prefers longer answers. We tell it not to.
- **Style bias:** The judge rewards a writing style (like bullet points) over actual content. We tell it exactly what style is expected.
- **Self-preference bias:** The judge prefers answers from its own model family. We use a judge from a different family, or a panel of judges.

Before trusting a judge in production, we check its scores against a small set of human-labeled examples. If the judge and the humans agree most of the time, we can trust it at scale.

### Evaluating AI Agents

Evaluating an agent is harder than evaluating an LLM. In [AI Agent Evaluation](https://outcomeschool.com/blog/ai-agent-evaluation), we must check not just the final answer, but also everything that happened in between - the plan, the tools picked, the order of calls, and the retries.

Let me tabulate the differences between LLM Evaluation and AI Agent Evaluation for your better understanding.

| Aspect          | LLM Evaluation    | AI Agent Evaluation                              |
| --------------- | ----------------- | ------------------------------------------------ |
| What we check   | Final text output | Final output + all steps in between              |
| Number of steps | One step          | Many steps                                       |
| Tool use        | No tools          | Many tool calls                                  |
| Cost tracking   | One LLM call      | Many LLM calls + tool calls                      |
| Failure modes   | Wrong text        | Wrong tool, wrong order, infinite loop, and etc. |

There are four main types of AI Agent Evaluation:

- **Outcome Evaluation:** We check only the final result of the task.
- **Trajectory Evaluation:** We check every step the agent took to reach the result.
- **Tool Use Evaluation:** We check whether the agent picked the right tools with the right arguments.
- **Planning Evaluation:** We check the quality of the agent's plan.

The key metrics we track are **Task Success Rate** (the most important one), **Tool Call Accuracy**, **Number of Steps per Task**, **Cost per Task**, **Latency per Task**, **Recovery Rate** (can the agent recover when a tool fails), **Safety Score**, and **Loop Detection**. A high success rate is useless if every task costs a lot of money or takes a very long time, so we must track all of these together.
