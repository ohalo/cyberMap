## 真实世界 AI 系统案例研究

现在，看看本指南中的组成部分是如何在我们日常使用的真实产品中组合起来的。

<a id="case-study-1-how-claude-code-works"></a>
### 案例研究 1：Claude Code 是如何工作的

[Claude Code](https://outcomeschool.com/blog/how-does-claude-code-work) 是 Anthropic 推出的一款在终端中运行的编码智能体。我们用自然语言给它一个任务，它通过阅读代码、编辑文件、运行命令并检查自己的工作来完成任务。

它的核心是包含三个阶段的智能体循环：

```
              +------------------+
              |   Your request   |
              +------------------+
                       |
                       v
              +------------------+
    +-------->|  Gather context  |
    |         +------------------+
    |                  |
    |                  v
    |         +------------------+
    |         |   Take action    |
    |         +------------------+
    |                  |
    |                  v
    |         +------------------+
    |         |  Verify results  |
    |         +------------------+
    |                  |
    +---- not done ----+
                       | done
                       v
              +------------------+
              |  Task complete   |
              +------------------+
```

在这里，我们可以看到本指南中的组成部分：

- **智能体循环与运行框架（Agent loop and harness）：** 收集上下文、执行动作、验证结果，然后重复直到完成。
- **工具调用（Tool calling）：** 用于搜索文件、读取文件、编辑文件和运行命令的工具，给了它眼睛和手。
- **验证（Verification）：** 它运行测试或程序来检查改动是否真的生效。一个通过的测试就是一个机器可校验的"完成"定义。
- **记忆（Memory）：** 一个 `CLAUDE.md` 文件保存着项目记忆，会被加载到每一次会话中。
- **护栏（Guardrails）：** 权限决定哪些动作在执行前需要我们批准。
- **子智能体（SubAgents）：** 大型搜索在拥有自己上下文的子智能体中运行，这样主上下文保持干净。
- **上下文压缩整理（Context compaction）：** 对长会话做摘要，让智能体能连续工作数小时。
- **智能体技能与 MCP（Agent Skills and MCP）：** 技能赋予它我们的工作方式，MCP 把它连接到外部工具。

<a id="case-study-2-how-cursor-works"></a>
### 案例研究 2：Cursor 是如何工作的

[Cursor](https://outcomeschool.com/blog/how-does-cursor-work) 是一款在代码编辑器之上叠加了 AI 大脑的编辑器。它是 RAG 与模型路由协同工作的绝佳范例。

- **对我们代码库的 RAG：** Cursor 把我们的代码切成分块（比如每个函数一块），把每个分块转成嵌入，并存储到向量数据库中。当我们问"我们在哪里校验用户密码？"时，它按语义搜索，并把匹配的代码发送给 LLM。
- **按任务进行模型路由：** 它为不同的任务使用不同的模型。

| 任务（Job） | 使用的模型（Model used） | 原因（Why） |
| ------------------- | ------------------------- | --------------------------------------------------------------- |
| Tab 自动补全 | 一个小型、快速的模型 | 建议必须在我们输入时立刻出现。 |
| 对话与智能体 | 一个大型、智能的模型 | 高难度的思考和代码编写需要最智能的模型。 |
| 应用改动 | 一个小型、快速的 Apply 模型 | 把所描述的改动合并进文件是一个简单、快速的任务。 |

在这里，我们可以看到每个模型都有一个明确的职责。大模型负责深度思考。小模型处理快速任务。这种组合让产品既智能又快速。

<a id="case-study-3-design-a-real-time-voice-ai-agent"></a>
### 案例研究 3：设计一个实时语音 AI 智能体

一个接听客服电话的语音智能体，是当今被问得最多的 AI 系统设计问题之一。它把流式、编排、工具调用、延迟预算和电话通信整合在一个系统中。

```
   User (Phone / Mobile App / Browser)
                 |
                 |  audio stream in both directions
                 |  (SIP/RTP for phone, WebRTC for app and browser)
                 v
   +-----------------------------------+
   |        Media Gateway (Edge)       |
   |  handles call setup, codecs,      |
   |  echo cancellation, jitter buffer |
   +-----------------------------------+
                 |
                 |  clean audio chunks (20 ms each)
                 v
   +-----------------------------------+
   |    Voice Agent Orchestrator       |
   |     (one session per call)        |
   |                                   |
   |  Voice Activity Detection (VAD)   |
   |  Turn Detection                   |
   |  Speech-to-Text (streaming)   --> |---> STT Service (GPU)
   |  LLM + Tools (streaming)      --> |---> LLM Service (GPU)
   |  Text-to-Speech (streaming)   --> |---> TTS Service (GPU)
   |  Interruption Handling            |
   +-----------------------------------+
          |                  |
          v                  v
   +--------------+   +---------------------------+
   | Tools / APIs |   | Storage                   |
   | (order DB,   |   | (recordings, transcripts, |
   |  booking,    |   |  logs, metrics)           |
   |  CRM, etc.)  |   +---------------------------+
   +--------------+
```

在这里，**媒体网关（Media Gateway）**是与电话网络或应用通信并清理音频的入口。**语音智能体编排器（Voice Agent Orchestrator）**是系统的核心，每次通话一个会话。它决定用户何时说完，把音频流式传给 STT，把文本传给 LLM，把回复传给 TTS，并处理打断。STT、LLM 和 TTS 服务运行在 GPU 上，由许多通话共享。

至于规模，假设我们每天有 100 万通电话，平均时长 5 分钟。那大约是每秒 12 通电话，在任意时刻大约有 12 x 300 = 3,600 通电话在进行。在高峰期，我们可以假设是它的 3 倍，约 1 万通并发电话，每通都需要一个流式 STT 会话、一个 LLM 会话和一个流式 TTS 会话。因此，成本主要是 GPU 成本，这就是为什么我们尽可能在任何地方都使用小型、快速的模型。

完整设计见我们关于[如何设计实时语音 AI 智能体](https://outcomeschool.com/blog/design-a-real-time-voice-ai-agent)的详细博客。

<a id="ai-system-design-interview-questions"></a>
