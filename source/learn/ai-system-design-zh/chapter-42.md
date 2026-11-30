## 提示词管理

在 AI 中，提示词决定行为。提示词中一个词的改变就可能改变模型产生的答案。因此，我们必须像对待代码一样对待提示词：

- 在 git 中对它们做版本管理
- 用评估来测试它们
- 逐步发布新提示词
- 质量下降时回滚

提示词管理系统存储：

- 提示词模板
- 版本
- 通过该版本的评估
- 哪些模型适用于该版本

工具：PromptLayer、Humanloop、LangSmith Prompts、Latitude。

在生产环境中，我们绝不会把提示词硬编码在应用代码里。我们从提示词管理系统中拉取它们，就像从配置服务中拉取配置一样。

有一些提示词技巧在生产中反复出现。[**思维链（CoT）提示**（Chain-of-Thought Prompting）](https://outcomeschool.com/blog/how-does-chain-of-thought-prompting-work)要求模型在给出最终答案前写出推理步骤，这能提高多步问题的准确率，但会消耗更多输出 Token。[**自一致性提示**（Self-Consistency Prompting）](https://outcomeschool.com/blog/self-consistency-prompting)通过采样对同一问题多次提问，并选出出现次数最多的最终答案，这让答案更可靠，但每条推理路径都要花费一次完整的 LLM 调用。[**思维树**（Tree of Thoughts）](https://outcomeschool.com/blog/how-does-tree-of-thoughts-work)更进一步：模型探索多条推理路径，对每一步进行判断，并从糟糕的路径回溯，这有助于解决类似搜索的问题，但会多花费许多次 LLM 调用。[**提示词链**（Prompt Chaining）](https://outcomeschool.com/blog/how-does-prompt-chaining-work)把一个大任务拆成更小的提示词，一个提示词的输出成为下一个的输入，从而让每一步都小而可测且可靠。

<a id="programmatic-prompting-with-dspy"></a>
### 使用 DSPy 进行程序化提示

现在，让我们看看编写提示词的另一种方式。一种新方法正开始取代手写的提示词：**DSPy**，这是斯坦福大学推出的一个框架，用于对语言模型进行编程，而非对它们进行提示。

DSPy 背后的理念很简单：我们不再把提示词写成字符串，而是用一个带类型的**签名（signature）**（输入字段和输出字段）来描述我们想要什么，DSPy 会自动把它编译成真正的提示词。我们还可以让 DSPy 运行一个优化器，在我们的评估集上尝试许多提示词变体，并选出得分最高的那个。

**DSPy 让我们像编译代码一样编译提示词。**

一个小小的 DSPy 示例，只为体会一下思路：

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

这里没有任何手写的提示词。DSPy 根据签名生成一个提示词，我们可以更换底层模型，或运行编译器来提升质量，而无需改动代码。

DSPy 并不能替代提示词管理——它是编写提示词本身的一种替代方式。它尤其适用于复杂的流水线（多步 RAG、智能体），在这些场景中手工调整每一个提示词会非常痛苦。

<a id="cost-optimization"></a>
