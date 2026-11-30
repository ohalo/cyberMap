## AI 智能体与智能体系统

**AI 智能体（AI Agent）**是一个能从我们这里接收一个目标、想出实现它的步骤、在需要时使用工具、并持续工作直到目标完成的系统。它不是一个只回答一个问题的普通 LLM。它是被包在一个循环里的 LLM，带有工具和记忆，其中 LLM 是决策者——它决定下一步采取什么行动、挑选合适的工具、读取循环反馈回来的结果，并规划下一步动作。

简单地说：

**[AI Agent](https://outcomeschool.com/blog/ai-agent) = LLM + 指令 + 工具 + 记忆 + 一个持续运行直到目标达成的循环。**

可以把 AI 智能体想象成第一天上班的新实习生。他们不会一口气把整件工作做完。他们阅读任务，思考先做什么，使用一个工具（打开文件、发送消息、运行查询），检查结果，然后决定下一步。他们不断重复，直到工作完成。AI 智能体做的是同样的事——只是更快，而且不知疲倦。

普通 LLM 给我们一个答案就停止。聊天机器人给出许多答案。AI 智能体既**说**又**做**，反复多次，直到任务完成。

<a id="the-five-core-parts"></a>
### 五个核心部件

每个 AI 智能体，无论多复杂，都有同样的五个核心部件。

```
+------------------------------------------------+
|                      Loop                      |
|                                                |
|   Instructions --->  +-------+                 |
|                      |       |                 |
|   Memory       --->  |  LLM  | <-----+         |
|                      +-------+       |         |
|                          |           |         |
|                          | pick      | result  |
|                          v           |         |
|                      +-------+       |         |
|                      | Tools | ------+         |
|                      +-------+                 |
+------------------------------------------------+
```

**1. LLM（大脑）。**这是推理引擎。它读取当前情况并决定下一步动作——要么挑选一个工具让循环去调用，要么返回最终答案。智能体中每一个有意义的决策都经过 LLM。LLM 本身并不调用工具——它只推荐使用哪个工具以及传入什么输入。真正调用工具的是循环。

**2. 指令（系统提示词）。**它告诉 LLM 它的职责是什么、有哪些工具、要遵守什么规则。没有好的指令，智能体就会迷茫。

**3. 工具（双手）。**这些是智能体可以采取的行动——搜索、计算、读取文件、调用 API、发送邮件、运行代码。每个工具都有一个名称、一段描述和一个输入模式（input schema）。

**4. [记忆](https://outcomeschool.com/blog/ai-agent-memory)。**它让智能体能够跟踪进展并避免重复工作。短期记忆是当前运行中的对话历史。长期记忆是我们希望智能体跨运行记住的任何东西——用户偏好、过去的决策、学到的知识。我们将在下一节深入探讨记忆。

**5. 循环（运行时）。**这是让智能体持续运转的代码。把提示词发给 LLM，读取 LLM 的响应，如果 LLM 挑选了工具，就运行该工具，把结果反馈回来，重复直到 LLM 说“完成”。正是循环使它成为智能体，而不只是聊天机器人。循环也是工具调用真正发生的地方——LLM 只决定使用哪个工具。

回到实习生的比喻——LLM 是实习生的大脑，指令是经理交办的工作说明书，工具是他们可以使用的笔记本电脑、邮件和办公系统，记忆是他们用来跟踪进展的笔记本，而循环则是让他们从一个任务推进到下一个任务的工作日本身。

拿掉其中任何一个，它就不再是 AI 智能体。

<a id="how-an-ai-agent-works-end-to-end"></a>
### AI 智能体如何端到端工作

```
   +----------------+
   |  User's Goal   |
   +----------------+
            |
            v
   +----------------+        +-------------+
   |      LLM       |------->|    Tool     |
   |  (decides:     |        +-------------+
   |   pick a tool  |              |
   |   or return    |              v
   |   final answer)|        +-------------+
   |                |<-------| Observation |
   +----------------+        +-------------+
            |
            | when goal is achieved
            v
   +----------------+
   |  Final Answer  |
   +----------------+
```

目标从顶部进入。LLM 查看它并决定两件事之一——循环接下来应该调用哪个工具，或者直接给出最终答案。当 LLM 挑选了一个工具，循环运行它并产生一个观察结果，该结果被反馈给 LLM。然后 LLM 再次决策。LLM、工具和观察结果之间的这个小循环持续运行，直到 LLM 判定目标已达成并返回最终答案。

这个循环也叫 [**agent loop**（智能体循环）](https://outcomeschool.com/blog/ai-agent-loop)（思考、行动、观察的循环），而围绕 LLM 运行它的代码称为 **harness（运行框架）**。我们有一篇关于 [Harness Engineering in AI（AI 中的运行框架工程）](https://outcomeschool.com/blog/harness-engineering-in-ai)的详细博客，深入讲解运行框架。

一个 AI 智能体的整体骨架用 Python 写出来是这样的：

```python
async def run_agent(user_goal, tools, max_steps=10):
    messages = [{"role": "user", "content": user_goal}]
    step = 0

    while True:
        # Safety stop: bail out if we hit the step limit
        if step >= max_steps:
            return "Reached step limit without completing the task."
        step += 1

        # Ask the LLM what to do next
        response = await call_llm(messages, tools)

        # If the LLM says "I am done", stop the loop and return the final answer
        if response.is_done:
            return response.final_answer

        # Otherwise, run each tool the LLM picked and feed the result back
        for tool_call in response.tool_calls:
            result = await call_tool(tool_call.name, tool_call.arguments)
            messages.append({
                "role": "tool",
                "name": tool_call.name,
                "content": str(result),
            })
```

这就是大约 20 行 Python 代码构成的完整 AI 智能体。一个 `while` 循环，里面一次 LLM 调用，一个针对停止信号的检查，以及一个把结果反馈回来的工具调用分支。我们在此之上添加的一切——记忆、并行工具调用、重试、日志——都是围绕这个核心循环的打磨。

<a id="types-of-ai-agents"></a>
### AI 智能体的类型

并非所有 AI 智能体都长一个样。大多数复用一小部分模式：

- **[ReAct Agent（ReAct 智能体）](https://outcomeschool.com/blog/react-agent)：**智能体在每一步都交替进行思考（Thought）、行动（Action）和观察（Observation）。这是最常见的模式。
- **[Plan-and-Execute Agent（规划-执行智能体）](https://outcomeschool.com/blog/plan-and-execute-agent)：**智能体先制定一个完整的计划，然后逐一执行每一步。适合长任务。
- **[Reflection Agent（反思智能体）](https://outcomeschool.com/blog/reflection-agent)：**智能体写出草稿，批评自己的工作，然后修订。适合质量比速度更重要的场景。
- **[Agentic RAG（智能体式 RAG）](https://outcomeschool.com/blog/agentic-rag)：**智能体决定何时以及如何检索文档，然后用它们来回答。
- **[Multi-Agent System（多智能体系统）](https://outcomeschool.com/blog/multi-agent-systems)：**多个具有不同角色的智能体协同工作。一个负责调研，另一个负责写作，再一个负责审查。
- **[Computer Use / Browser Agent（计算机操作 / 浏览器智能体）](https://outcomeschool.com/blog/how-do-computer-use-agents-work)：**智能体看到屏幕截图，决定点击哪里、输入什么，像人一样驱动鼠标和键盘。示例：[Claude Code](https://outcomeschool.com/blog/how-does-claude-code-work)（Computer Use 现已集成在 Claude Code 中）。
- **[Deep Research Agent（深度研究智能体）](https://outcomeschool.com/blog/deep-research-agent)：**智能体把一个大问题拆成更小的子问题，分轮次搜索网络并阅读大量来源，反思还缺什么，最后写出一篇带引用的长报告。

这些模式并不互斥。真实系统常常组合多种模式——例如，一个用 Agentic RAG 做知识查询的 ReAct 智能体，并在最后加一个反思步骤来保证质量。

<a id="computer-use-and-browser-agents"></a>
### 计算机操作与浏览器智能体

现在，让我们更深入地看看计算机操作智能体。这类新型智能体值得单独讨论，因为它在几个方面改变了系统设计。

普通的工具调用智能体与 API 打交道。计算机操作智能体没有 API 可调用。它像人一样看着屏幕，点击人会点击的按钮。正因如此，它能驱动任何 Web 应用、任何桌面应用，甚至完全没有 API 的系统。

架构如下所示：

```
   +---------------+
   |  User's Goal  |
   +---------------+
            |
            v
   +---------------+    screenshot    +-----------------+
   |     LLM       | <--------------- | Browser /       |
   | (vision +     |   click, type    | Desktop / OS    |
   |  reasoning)   | ---------------> |                 |
   +---------------+                  +-----------------+
            |
            v
   +---------------+
   | Final Answer  |
   +---------------+
```

模型把屏幕看作一张图像，决定一个 UI 动作（在某个坐标点击、输入文本、滚动），运行时执行该动作，然后下一张截图返回回来。如此循环直到完成。

浏览器智能体是同样的思路，只是局限于 Web 浏览器。像 Playwright 这样的控制器驱动浏览器，除了截图之外，智能体还能读取页面结构（DOM 和无障碍树 accessibility tree），并对带编号的元素而不是原始坐标执行操作。我们有一篇关于 [How do Browser Agents work?（浏览器智能体如何工作？）](https://outcomeschool.com/blog/how-do-browser-agents-work)的详细博客，逐步讲解它。

设计启示：

- **需要具备视觉能力的模型。**LLM 必须是多模态的。每一步我们都要支付图像 Token 的成本。
- **慢。**每一步都是一次截图加一次模型决策再加一次动作。端到端的任务需要几分钟。
- **沙箱至关重要。**智能体拥有完整的键盘和鼠标访问权限。我们把它运行在虚拟机或浏览器沙箱中，这样误操作就不会损坏宿主机系统。
- **对高风险操作引入[人在回路（Human-in-the-loop）](https://outcomeschool.com/blog/human-in-the-loop-agents)。**在点击“支付 1000 美元”或“全部删除”之前，智能体应该先询问用户。
- **失败恢复。**UI 变化会让智能体失效。我们需要重试、保存截图用于调试，以及兜底路径。

计算机操作智能体擅长填表单、从没有 API 的 Web 应用抓取数据、操作遗留的企业 UI，以及运行后台办公流程等任务。它们用一种灵活得多的方案取代了传统的 RPA（机器人流程自动化，Robotic Process Automation）。

<a id="common-failure-modes"></a>
### 常见失败模式

AI 智能体很强大，但它们会以特定的方式失败：

- **无限循环。**给步数设置一个硬上限。
- **选错工具。**把工具描述写得非常清晰。描述里的每个字都很重要。
- **幻觉动作。**使用 LLM 原生的工具调用支持，并在运行工具前校验输入。
- **上下文溢出。**对话历史变得太大，装不进模型的上下文窗口。对较早的步骤做摘要，或丢弃过时的观察结果。
- **过早停止。**智能体在任务完成前就放弃。在指令中明确说明任务何时才算真正完成。

生产级 AI 智能体主要是关于如何妥善处理这些失败模式。让一个演示跑起来很容易。难的是让它在成千上万种各不相同的真实用户请求中保持稳定。

<a id="ai-orchestration-vs-ai-agents"></a>
### AI 编排与 AI 智能体

接下来，下一个大问题是：我们到底需不需要智能体？许多真实的 AI 产品并不需要。

[**AI Orchestration（AI 编排）**是指将多个 AI 组件——如 LLM、工具、数据源和智能体——协调起来协同工作，以完成一项复杂任务的过程。](https://outcomeschool.com/blog/ai-orchestration)可以把它想象成管弦乐队里的指挥。指挥决定谁什么时候演奏、谁演奏得响一些、谁停下来。

关键区别在于谁控制流程。在 AI 编排中，开发者定义步骤，LLM 在每个步骤内部完成工作。在 AI 智能体中，LLM 自己决定下一步做什么。

让我把 AI 编排与 AI 智能体的区别列成表格，方便你理解。

| 方面 | AI 编排 | AI 智能体 |
| --------------------- | ---------------------- | --------------------------- |
| 谁控制流程 | 开发者 | LLM |
| 流程类型 | 固定，预先定义 | 动态，运行时决定 |
| 可预测性 | 高 | 低 |
| 最适合 | 已知的工作流 | 开放式任务 |
| 成本控制 | 更容易 | 更难 |
| 调试 | 更容易 | 更难 |

常见的编排模式有**顺序（Sequential）**（一步步来）、**并行（Parallel）**（同时执行独立的步骤）、**条件（Conditional）**（基于输出做分支）、**循环（Loop）**（重复直到检查通过）和 **Orchestrator-Worker（编排者-执行者）**（一个 LLM 拆分任务并把各部分交给执行者）。像这样的简单步骤链也叫 [Prompt Chaining（提示词链）](https://outcomeschool.com/blog/how-does-prompt-chaining-work)，其中一个提示词的输出成为下一个提示词的输入。

在真实系统中，我们常常把两者结合使用。我们用 AI 编排处理高层流程，当某个步骤是开放式的时候，就在该步骤内部放一个 AI 智能体。**从固定的工作流开始。只有当步骤无法提前预知时，才求助于智能体。**

<a id="loop-engineering"></a>
### 循环工程

当我们确实使用智能体时，循环是大部分质量的来源。[**Loop Engineering（循环工程）**是设计 AI 智能体所运行的重复循环的实践，使智能体在任务上持续取得真正的进展，并在正确的时刻以正确的结果停下来。](https://outcomeschool.com/blog/what-is-loop-engineering)

以下是循环中我们这些工程师必须决定的部分：

- **目标：**清楚地说明什么算完成。“修复这个 bug”很弱。“名为 `test_login` 的测试通过”很强，因为机器可以检查它。
- **步数预算：**最大轮次数量。预算耗尽时，智能体停止并如实报告它没有完成。
- **工具：**一份简短而精准的工具清单，比一份冗长且互相重叠的清单能带来好得多的循环。
- **观察：**工具运行后我们回贴的内容。一个返回一万行输出的工具会淹没循环，所以我们要裁剪或摘要它。
- **记忆：**从一轮带到下一轮的东西。完整历史诚实但昂贵。滚动摘要便宜但可能丢失细节。
- **失败反馈：**“Error（错误）”什么也教不了。“在路径 `src/mian.py` 找不到文件，你是不是指 `src/main.py`”能让智能体在下一轮就恢复。

在这里，我们可以看到目标为什么如此重要。当机器能够检查任务是否完成时，AI 的效果最好。我们有一篇详细的博客，讲为什么 [AI is only as good as our definition of done（AI 的水平取决于我们对“完成”的定义）](https://outcomeschool.com/blog/ai-is-only-as-good-as-our-definition-of-done)。

简而言之：**提示词工程（Prompt Engineering）决定模型听到什么，上下文工程（Context Engineering）决定模型知道什么，而循环工程（Loop Engineering）决定模型随着时间被允许做什么。**

<a id="graph-engineering"></a>
### 图工程

[**Graph Engineering（图工程）**是把 AI 系统设计成一张图的实践，其中工作的每一步都是一个节点，从一步到另一步的每条路径都是一条边。](https://outcomeschool.com/blog/what-is-graph-engineering)一份共享的**状态（state）**在图中流转，条件边做决策，循环则让系统在检查失败时重新做一遍工作。

让我把循环工程与图工程的区别列成表格，方便你理解。

| 要点 | 循环工程 | 图工程 |
| ------------------------- | ------------------------------------- | ------------------------------------------ |
| 谁决定下一步 | 模型决定 | 我们的代码根据模型的输出决定 |
| 结构 | 一个思考与行动的循环 | 许多由边连接起来的节点 |
| 每次运行的路径 | 每次都不同 | 相同情境下走相同路径 |
| 测试 | 困难，因为路径不断变化 | 容易，我们可以一次测一个节点 |
| 最适合 | 开放式且未知的任务 | 阶段清晰的已知工作 |

像 [LangGraph](https://outcomeschool.com/blog/how-does-langgraph-work)这样的框架正是建立在这个理念之上。[LangChain](https://outcomeschool.com/blog/how-does-langchain-work)为我们提供构建块（提示词、链、检索器和输出解析器），用于把 LLM 与我们的数据和工具连接起来。

如果你想通过真实项目（包括构建我们自己的 AI 智能体）来学习 AI 智能体、智能体式 AI、工具使用、记忆、MCP、子智能体和多智能体系统，可以看看 Outcome School 的 [AI and Machine Learning Program（AI 与机器学习课程）](https://outcomeschool.com/program/ai-and-machine-learning)。

<a id="tool-calling"></a>
