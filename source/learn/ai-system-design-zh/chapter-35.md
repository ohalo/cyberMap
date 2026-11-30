## AI 智能体的记忆

LLM 本身是**无状态的**。每次我们调用它，都像是在和一个从未见过我们的人说话。**[AI 智能体记忆（AI Agent Memory）](https://outcomeschool.com/blog/ai-agent-memory)**是我们围绕 LLM 构建的一切，用来给它一种能够记住的感觉。LLM 实际上并不会记住。是智能体代它记住。

说得直白一点，**[记忆（Memory）](https://outcomeschool.com/blog/ai-agent-memory)是让一个无状态的 LLM 表现得像能跨轮次、跨会话、跨用户记住事情的系统。**

<a id="the-memory-stack"></a>
### 记忆栈

AI 智能体记忆并不是单一的东西。它是一个由多层构成的栈，每一层都有不同的寿命和用途。

```
+--------------------------------------------+
|              AI Agent Memory               |
|                                            |
|  Layer 1: Context Window (in the prompt)   |
|     - In the current prompt                |
|     - Lost when context overflows          |
|                                            |
|  Layer 2: Short-Term Memory (session)      |
|     - Scratchpad, current task state       |
|     - Lost when the session ends           |
|                                            |
|  Layer 3: Long-Term Memory (persistent)    |
|     - Facts about the user                 |
|     - Past conversations                   |
|     - Learned preferences                  |
|                                            |
|  Layer 4: External Knowledge (tools/RAG)   |
|     - Documents, databases, APIs           |
|     - Queried, not maintained by agent     |
+--------------------------------------------+
```

**第一层——上下文窗口（Context Window）。**这是 LLM 在单次调用中看到的文本。它是最快的记忆，因为 LLM 直接读取它。但它也是最小的。一旦它满了，旧的消息就不得不被丢弃或摘要。

**第二层——短期记忆（Short-Term Memory）。**这是智能体在单个任务或会话中使用的草稿纸。它保存计划、当前步骤和中间结果。当会话结束时，这部分记忆通常就消失了。

**第三层——长期记忆（Long-Term Memory）。**这是能够跨对话和会话存续的持久记忆。它存储用户事实、偏好、过往对话摘要以及习得的行为。正是它让智能体感觉自己“认识”用户。在长期记忆内部，还有进一步的子类型——**情景记忆（episodic）**（过去的经历）、**语义记忆（semantic）**（事实和概念）以及**程序记忆（procedural）**（如何做事）。

**第四层——外部知识（External Knowledge）。**这是智能体能够查询但并不维护的一切——文档、数据库、API、Web。智能体从这些来源读取，但不会把它们当作自己的记忆写回。

这四层协同工作。上下文窗口是 LLM 的书桌。短期记忆是书桌旁的记事本。长期记忆是抽屉里的私人日记。外部知识是街对面的图书馆。我们希望保持书桌整洁、记事本有条理、日记可信、图书馆有索引。

<a id="the-four-core-operations"></a>
### 四项核心操作

无论我们有多少层，每个记忆系统只做四件事：

**1. 写入（Write）。**保存新信息。当用户说“我更喜欢用 Go 写代码”后，我们把“首选语言：Go”写入长期记忆。

**2. 读取（Read）。**在需要时把相关信息取回来。这通常是最难的部分。我们并不想要所有东西，只想要此刻重要的内容。

**3. 更新（Update）。**当新信息与已有记忆冲突时，修改已有记忆。如果用户上个月最喜欢的语言还是 Python，现在是 Go，那么记忆必须被更新。

**4. 遗忘（Forget）。**移除那些过时的、错误的或不再相关的记忆。如果没有遗忘，记忆存储会无限增长，检索也会越来越差。

**记忆系统 = 写入 + 读取 + 更新 + 遗忘。**

如果其中任何一个环节出问题，整个记忆系统就会崩坏。

<a id="how-memory-flows-at-runtime"></a>
### 运行时记忆如何流动

```
                   User Message
                        |
                        v
          +----------------------------+
          |        READ Memory         |
          |  - Long-Term (user facts,  |
          |    preferences, summaries) |
          |  - Short-Term (plan,       |
          |    recent steps)           |
          +-------------+--------------+
                        |
                        v
          +----------------------------+
          |       Build Prompt         |
          |  (system prompt +          |
          |   retrieved memories +     |
          |   user message)            |
          +-------------+--------------+
                        |
                        v
          +----------------------------+    +---------------------+
          |            LLM             |<-->| External Knowledge  |
          |    (reasons, replies)      |    | (tools, RAG, APIs)  |
          +-------------+--------------+    +---------------------+
                        |
                        v
          +----------------------------+
          |        WRITE Memory        |
          |  - Short-Term (new step)   |
          |  - Long-Term (if worth     |
          |    keeping)                |
          +-------------+--------------+
                        |
                        v
                     Response
```

用大白话描述同样的流程：在每一轮中，智能体检索相关记忆、构建提示词、调用 LLM（LLM 可能会推荐一个工具，然后由循环去执行它）、写入新记忆，并作出响应。**读取 -> 构建提示词 -> 响应 -> 写入，每一轮都是如此。**

学习这一点的最好方式是通过一个例子。

**用户第 1 轮：**“我叫 Priya，我用 Go 写代码。”

- 长期记忆是空的。没有可检索的内容。
- LLM 回应：“很高兴认识你，Priya。”
- 智能体写入长期记忆：“用户的名字是 Priya。首选语言：Go。”

**用户第 2 轮（一周后）：**“帮我写一个反转字符串的函数。”

- 智能体搜索长期记忆。它检索到：“Priya，偏好 Go。”
- 提示词变成：系统提示词 +“用户是 Priya，偏好 Go”+“帮我写一个反转字符串的函数。”
- LLM 用一个 Go 函数回应，并且称呼 Priya。

第二轮感觉很个性化，尽管它发生在一周之后。LLM 本身什么都不记得。是智能体替它完成了所有记忆。

这正是 ChatGPT 在历次对话中都显得个性化的原因。我们有一篇详细的博客文章讲[ChatGPT 是如何记住你的？](https://outcomeschool.com/blog/how-does-chatgpt-remember-you)。

<a id="what-to-store-and-what-not-to-store"></a>
### 该存什么，不该存什么

最大的错误之一就是存得太多。

**应该存这些：**

- 稳定的用户事实（姓名、角色、语言、时区）。
- 强烈的偏好（喜欢简短回答、希望代码用 Python）。
- 过往任务的结果（什么有效、什么失败）。
- 影响未来工作的决策（架构选择、策略、约束）。

**不要存这些：**

- 每一条消息。上下文窗口里已经有正在进行的对话。
- 低信号的闲聊（“嗨”“谢谢”“好的”）。
- 已经在短期记忆中的临时状态。
- 未经我们许可保存的敏感数据。

简单说：

**存下周还会重要的内容。跳过只在这一分钟重要的内容。**

像 Mem0、Letta（前身为 MemGPT）和 Zep 这样的工具，就是专门为管理智能体记忆而构建的。

<a id="multi-agent-systems"></a>
