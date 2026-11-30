## 多模态系统

到目前为止，我们讨论的都是纯文本模型。但现代 AI 系统同样要处理图像、音频和视频。这类系统被称为[**多模态**](https://outcomeschool.com/blog/multimodal-ai)系统。简单来说，多模态模型能够理解、有时还能生成不止一种类型的数据。在模型内部，每种数据都会被转换为共享空间中的嵌入，因此一张猫的图片和单词“cat”会落在相近的位置。

例如：

- ChatGPT 可以看图并描述图片内容。
- Whisper 可以接收音频并转录成文字。
- Veo 和 Sora 可以根据文本生成视频。
- GPT-5.5 可以根据网页截图编写代码。

在多模态系统中，系统设计需要考虑一些额外问题。

<a id="storage"></a>
### 存储

图像、音频和视频体积很大。我们不会把它们存在普通数据库里，而是存放在**对象存储（blob storage）**（AWS S3、Cloudflare R2）中，数据库里只保存 URL 或 ID。

<a id="pre-processing-pipeline"></a>
### 预处理流水线

在把媒体数据发送给 LLM 之前，我们通常会：

- 调整图像尺寸（LLM 只需要特定分辨率）
- 转换格式（音频把 mp3 转成 wav，视频把 mp4 拆成帧）
- 压缩以降低 Token 成本（有些图像模型按像素计费）

<a id="token-cost"></a>
### Token 成本

图像、音频和视频消耗的 Token 远多于文本。一张高分辨率图像可能要花 1500 到 3000 个 Token，一段 1 分钟的音频可能要花 1000 个 Token。成本跟踪必须把这一点考虑进去。我们有一篇详细博客文章[视觉语言模型（VLM）是如何工作的？](https://outcomeschool.com/blog/vision-language-model-vlm)，解释了图像如何被转换成 LLM 可以读取的 Token。

<a id="output-modalities"></a>
### 输出模态

有些模型只输出文本，但可以接受图像输入；有些模型则能输出图像、音频或视频。架构必须为每个模型处理好相应的输入和输出通道。

<a id="latency"></a>
### 延迟

生成图像或视频比生成文本慢得多，视频可能需要几分钟。因此多模态系统大量使用异步处理和流式传输。

<a id="voice-and-realtime-apis"></a>
### 语音与实时 API

接下来，我们来讨论语音 AI。这是一种特殊且越来越重要的多模态场景。语音 AI 应用（如 ChatGPT Voice、电话客服机器人或会议助手）需要实时完成三件事：

- **STT（语音转文字）：**把用户的语音转换成文本。
- **LLM：**对文本进行推理并生成回复。
- **TTS（文字转语音）：**把回复转换回音频。

在朴素的实现里，我们先跑完 STT，再跑完 LLM，最后跑完 TTS。用户会在几秒内听不到任何声音，体验很糟糕。

在生产环境中，我们使用**双向流式处理**：STT 在用户说话时流式输出文本，LLM 一拿到部分输入就开始思考，TTS 在最初的几个词准备好后立刻流式输出音频。

```
                  bidirectional streaming
   User speaks --> STT --> partial text --> LLM --> partial text
                                                       |
                                                       v
   User hears <-- TTS <-- partial audio <----------- response
```

传输层通常是 **[WebRTC](https://outcomeschool.com/blog/voice-and-video-call)**（浏览器原生、专为实时音视频设计的协议）、**WebSocket**（长连接的双向通道）或 **SIP**（电话网络用于建立语音通话的标准协议）。普通的 HTTP 跟不上。

要了解这些传输方式的区别，我们有一篇详细博客文章[WebRTC 和 WebSocket 在语音 AI 智能体中有何不同？](https://outcomeschool.com/blog/webrtc-vs-websocket-for-voice-ai)，解释了为什么丢包会让 WebSocket 上的音频卡住、WebRTC 如何通过 UDP、抖动缓冲和回声消除把延迟压低，以及什么时候该用哪种。

我们有一篇详细博客文章[实时语音流水线中的音频帧和分块大小是什么？](https://outcomeschool.com/blog/audio-frames-and-chunk-sizes)，解释了音频如何被切成小帧、如何计算帧大小，以及分块大小如何在延迟与开销之间权衡。

我们还有一篇详细博客文章[为什么 8 kHz、16 kHz 和 24 kHz 这样的采样率对语音智能体很重要？](https://outcomeschool.com/blog/sample-rates-for-voice-agents)，解释了为什么电话音频以 8 kHz 到来、语音识别为什么期望 16 kHz、语音输出为什么常用 24 kHz，以及采样率不匹配时会出什么问题。

我们有一篇详细博客文章[Opus 编解码器如何为实时通话压缩语音？](https://outcomeschool.com/blog/opus-codec)，解释了 Opus 如何通过 SILK 和 CELT 引擎把语音压缩约 30 倍、如何在静音时节省数据，以及如何处理丢包。

我们还有一篇详细博客文章[抖动缓冲如何在糟糕的网络下保持语音流畅？](https://outcomeschool.com/blog/jitter-buffer)，解释了抖动缓冲如何暂存并重排到达的数据包、固定抖动缓冲与自适应抖动缓冲的区别，以及迟到和丢失的数据包如何处理。

我们有一篇详细博客文章[丢包隐藏如何掩盖缺失的音频？](https://outcomeschool.com/blog/packet-loss-concealment)，解释了接收端如何用听起来合理的声音填补丢失的数据包、这些方法如何从播放静音演进到重复语音的音高，以及 Opus 这类编解码器和神经网络如何做出更好的猜测。

我们还有一篇详细博客文章[语音 AI 智能体如何接听电话？](https://outcomeschool.com/blog/phone-calls-in-voice-agents)，解释了通话如何从电话网络经由电话服务商到达我们的服务器、主叫方的语音如何以小块音频流的形式通过 WebSocket 到达、智能体如何回话并处理打断，以及通话如何结束或转接给人工。

我们有一篇详细博客文章[SIP 和 RTP 如何把电话呼叫送到语音智能体？](https://outcomeschool.com/blog/sip-and-rtp)，解释了 SIP 如何呼叫语音智能体并通过 SDP 协商音频格式、RTP 如何用带序列号和时间戳的小数据包承载语音、智能体如何处理这些数据包，以及通话如何结束。

我们还有一篇详细博客文章[为什么电话音频会让语音识别变差？](https://outcomeschool.com/blog/phone-audio-and-speech-recognition)，解释了电话通话如何削掉我们声音中的高频部分、编解码器、丢包和噪声如何进一步损害音频、为什么在干净音频上训练的模型难以处理电话音频，以及我们可以做些什么来提升电话通话中的语音识别效果。

我们还有一篇详细博客文章[语音智能体中的 DTMF 按键输入是如何工作的？](https://outcomeschool.com/blog/dtmf-in-voice-agents)，解释了每次按键如何变成两个音调、这些音调如何以音频内嵌或独立事件的形式到达智能体、智能体如何收集数字并传给 LLM，以及像 PIN 这样的敏感数字如何避免进入 LLM。

我们有一篇详细博客文章[语音信箱和答录机检测是如何工作的？](https://outcomeschool.com/blog/answering-machine-detection)，解释了外呼语音智能体如何判断接听的是真人还是语音信箱、基于语音和静音的时序规则如何识别出大量机器、如何找到提示音、音频模型和转录文本如何让判断更准确，以及检测会在哪些地方失效。

我们有一篇详细博客文章[外呼语音智能体是如何工作的？](https://outcomeschool.com/blog/outbound-calling-voice-agent)，解释了智能体如何决定打给谁、什么时候打、通话如何通过电话服务商到达手机、如何区分真人和语音信箱、如何开启并推进对话，以及每次通话如何以保存的结果和下一次尝试的计划收尾。

我们还有一篇详细博客文章[语音智能体如何带着上下文把通话转接给人工？](https://outcomeschool.com/blog/call-transfer-with-context)，解释了智能体如何判断何时需要人工、它会打包哪些上下文并附上 LLM 写的摘要、冷转接与热转接的区别，以及通话和上下文如何通过 SIP 头域和上下文存储一起送达人工坐席。

现代服务商提供了把三者打包在一起的**实时 API**：OpenAI Realtime API、Amazon Polly Bidirectional Streaming、Deepgram Voice Agent、Inworld、Soniox、x.ai Voice。它们把 STT、LLM 和 TTS 压缩进一条低延迟流水线。

语音 AI 的延迟目标很苛刻。端到端的语音到语音延迟低于 800 ms 时感觉像正常对话，超过 1.5 s 就让人觉得卡顿。这比文本聊天严格得多。

语音智能体最重要的指标是**语音到语音延迟（Voice-to-Voice Latency）**，即从用户停止说话到听到智能体回复第一个声音之间的时间。我们来看看在目标为 800 ms 的级联流水线中，每一毫秒都花在哪里：

| 阶段                               | 目标                | 说明                                                  |
| ----------------------------------- | ------------------- | ------------------------------------------------------ |
| 网络：用户到服务器（音频上行）  | 30 到 80 ms         | 取决于距离。部署在离用户近的区域。 |
| 轮次检测等待                       | 150 到 300 ms       | 用语义模型做动态静音阈值判断。         |
| STT 最终转录                       | 50 到 150 ms        | 流式 STT 已经准备好大部分词。            |
| LLM 首 Token 时间                  | 150 到 300 ms       | 小而快的模型、提示词缓存、短上下文。       |
| LLM 首句完成                       | 100 到 200 ms       | 流式输出 Token，首句较短。             |
| TTS 首个音频字节时间               | 80 到 200 ms        | 流式 TTS。                                         |
| 网络：服务器到用户（音频下行） | 30 到 80 ms         | 再加上客户端的抖动缓冲。                          |
| **总计**                           | **600 到 1,300 ms** | 目标 p50 为 800 ms，p95 低于 1.2 s。              |

可以看到，没有任何一个阶段是可以忽略的。有几条规则值得记住：

- **全部流式化。**永远不要等完整转录、完整 LLM 回复或完整 TTS 输出。
- **阶段重叠。**TTS 在说第一句时，LLM 已经在写第二句。
- **同地部署。**把编排器、STT、LLM 和 TTS 放在同一个数据中心。它们之间每多一次网络跳转就增加 10 到 50 ms。
- **预热连接。**在通话开始前就保持到 STT 和 TTS 的连接处于打开状态。
- **预生成问候语。**开场白总是固定的，所以缓存它的音频并立即播放。
- **用填充语争取时间。**一句轻快的“好的，我查一下”能让 2 秒的工具调用显得理所当然。

我们有一篇详细博客文章[如何为语音 AI 智能体制定延迟预算？](https://outcomeschool.com/blog/voice-agent-latency-budget)，解释了如何选定目标、把它拆分到每个阶段、测量 p50 和 p95 的真实数字，以及先砍掉最大的延迟。

我们有一篇详细博客文章[语音智能体的语音到语音延迟是如何测量的？](https://outcomeschool.com/blog/voice-to-voice-latency)，解释了如何用通话的双通道录音正确测量这个数字，并在大量通话中跟踪 p50 和 p95。

我们有一篇详细博客文章[为什么首个音频输出时间比总响应时间更重要？](https://outcomeschool.com/blog/time-to-first-audio)，解释了用户感知到的只是第一个声音之前的沉默，以及流式传输如何把回复的其余部分藏在聆听时间里。

我们有一篇详细博客文章[句子分块如何更快地把 LLM 输出送进 TTS？](https://outcomeschool.com/blog/sentence-chunking-for-tts)，解释了智能体如何把流式 Token 切成句子，并在 LLM 仍在写作时就把每句发给 TTS。

我们有一篇详细博客文章[TTS 模型如何在完整句子到来之前就开始说话？](https://outcomeschool.com/blog/streaming-tts)，解释了少量词的向前预览，以及边读边说的新模型，如何让 TTS 早点开口的同时仍听起来自然。

我们有一篇详细博客文章[投机式 LLM 生成如何在用户说完之前就开始回复？](https://outcomeschool.com/blog/speculative-generation-in-voice-agents)，解释了智能体如何在轮次结束被确认之前就把用户的话发给 LLM、把回复藏在缓冲区里，只在最终词语匹配时才播放，从而把 LLM 时间藏进静音等待里。

我们有一篇详细博客文章[填充短语如何在语音智能体中隐藏延迟？](https://outcomeschool.com/blog/filler-phrases-in-voice-agents)，解释了当工具调用运行时智能体如何说一句“我帮你查一下”这样的短句、生成它的几种方式，以及如何把它留在对话历史里。

我们有一篇详细博客文章[语音智能体如何隐藏慢速工具调用的延迟？](https://outcomeschool.com/blog/slow-tool-calls-in-voice-agents)，解释了智能体如何立刻说一句短话、在漫长等待中给出进度更新、在工具后台运行时持续说话、提前启动只读工具，以及如何处理超时。

其他语音特有的问题：

- **语音活动检测（VAD）：**判断用户何时说完，以便模型开始思考。我们有一篇详细博客文章[语音 AI 智能体中的轮次交接](https://outcomeschool.com/blog/what-is-turn-taking-in-a-voice-ai-agent)，解释了轮次结束检测、语义轮次检测和附和回应（backchannels）。我们有一篇详细博客文章[端点检测如何判断用户已经说完？](https://outcomeschool.com/blog/endpointing-in-voice-agents)，解释了静音计时器、基于词语和基于声音的轮次检测器，以及智能体如何把它们结合起来，在不打断用户的前提下快速回复。我们有一篇详细博客文章[基于静音的轮次检测和基于模型的轮次检测有何不同？](https://outcomeschool.com/blog/silence-vs-model-based-turn-detection)，解释了固定静音超时为什么会失效，以及轮次检测模型如何读取词语和声音来判断用户何时说完。我们有一篇详细博客文章[动态端点检测如何适应用户的说话速度？](https://outcomeschool.com/blog/dynamic-endpointing)，解释了智能体如何学习每个用户正常的停顿并把它转化为等待时间，让说话快的人得到快速回复、说话慢的人不被打断。我们有一篇详细博客文章[语音智能体如何应对用户思考时的长时间停顿？](https://outcomeschool.com/blog/long-pauses-in-voice-agents)，解释了智能体如何利用词语、语气和灵活的等待时间熬过思考停顿，以及当用户长时间沉默时如何温和地确认。我们有一篇详细博客文章[语音智能体如何知道电话号码或邮箱还没说完？](https://outcomeschool.com/blog/unfinished-input-in-voice-agents)，解释了智能体如何结合刚提出的问题、对值是否完整的检查以及轮次检测模型，在用户逐段念出电话号码或邮箱时继续聆听。我们有一篇详细博客文章[为什么语音智能体会打断用户说到一半的话？](https://outcomeschool.com/blog/voice-agents-cutting-users-off)，解释了静音计时器为什么会把句中停顿误判为轮次结束、单纯延长等待时间为什么会让智能体变慢，以及语义轮次检测和打断（barge-in）处理如何解决这一问题。
- **打断处理（barge-in）：**当用户在智能体说完之前开始说话时会发生什么。我们必须取消 LLM 和 TTS 流，告诉客户端丢弃已缓冲但尚未播放的音频，并把历史中智能体上一轮的内容裁减到用户实际听到的那些词。否则下一轮 LLM 会以为用户听到了他们根本没听到的内容。我们有一篇详细博客文章[语音 AI 智能体中的打断（barge-in）](https://outcomeschool.com/blog/what-is-barge-in-in-a-voice-ai-agent)，解释了回声消除、误触发打断，以及智能体如何检测真正的打断。我们有一篇详细博客文章[语音智能体如何区分真实打断与咳嗽或背景噪声？](https://outcomeschool.com/blog/interruption-vs-background-noise)，解释了噪声抑制、语音活动检测、最短语音时长和词语检查如何防止咳嗽和背景声音打断智能体。我们有一篇详细博客文章[什么是附和回应，为什么“嗯哼”不该让智能体停下？](https://outcomeschool.com/blog/backchannels-in-voice-agents)，解释了像“嗯哼”“好的”这样的短音为什么表示“请继续”，以及智能体如何利用声音的长度、词语、语气和时机继续说下去。我们有一篇详细博客文章[语音智能体如何在被打断时立即停止说话？](https://outcomeschool.com/blog/stopping-speech-on-interruption)，解释了智能体如何清空从设备到服务器所有音频等待的位置、取消 TTS 和 LLM、用回复编号忽略迟到的音频，并只保存用户实际听到的那部分回复。我们有一篇详细博客文章[为什么 TTS 音频缓冲会让打断变慢？](https://outcomeschool.com/blog/tts-audio-buffering)，解释了生成速度超过实时的音频为什么会在缓冲区堆积，以及节奏控制如何只在设备上保留少量音频，让智能体能快速停下。我们有一篇详细博客文章[语音智能体如何把记忆裁剪到只有用户实际听到的内容？](https://outcomeschool.com/blog/truncating-context-on-interruption)，解释了智能体如何测量播放了多少音频、用词级时间戳把这段时间换算成词，并据此裁剪已保存的回复。我们有一篇详细博客文章[语音智能体如何从误触发打断中恢复？](https://outcomeschool.com/blog/false-interruption-recovery)，解释了智能体如何暂停而不是停止、短暂等待以确认用户是否真的说话，然后从暂停处继续回复。我们有一篇详细博客文章[语音智能体如何处理用户和智能体同时说话？](https://outcomeschool.com/blog/overlapping-speech-in-voice-agents)，解释了智能体如何在说话时继续聆听、用回声消除去掉自己的声音、判断用户的声音是打断、附和还是噪声，然后决定继续说还是停下把话语权交给用户。
- **说话人分离（Diarization）：**在一次多人通话中分辨谁说了什么。
- **噪声与口音鲁棒性：**在嘈杂环境和非标准口音下，STT 质量会快速下降。我们有一篇详细博客文章[语音智能体如何应对口音和嘈杂环境？](https://outcomeschool.com/blog/accents-and-noise-in-voice-agents)，解释了噪声抑制、语音活动检测、用大量不同声音训练的 STT 模型、上下文和确认机制如何协同工作，保证转录正确。
- **语言切换：**许多来电者会说两种或更多语言并在通话中途切换，锁定单一语言的智能体会记下胡言乱语。我们有一篇详细博客文章[语音智能体如何检测并切换用户通话中的语言？](https://outcomeschool.com/blog/language-switching-in-voice-agents)，解释了智能体如何从音频和文本中识别所说语言、用置信度避免错误切换、同时更新 STT、LLM 和 TTS，以及如何处理混合语言语音。
- **情绪与语气：**语音一旦变成文本，智能体就失去了来电者的感受，对沮丧的来电者给出欢快的回复会让他们觉得没被听见。我们有一篇详细博客文章[语音智能体如何让语气和情绪与用户匹配？](https://outcomeschool.com/blog/emotion-matching-in-voice-agents)，解释了智能体如何从词语和声音中检测情绪、结合两种信号、决定回复的语气、选词，并让 TTS 以合适的语速、音高和温度说话。
- **口头回复：**来电者是听回复而不是读回复，所以 Markdown、项目符号、链接和长段落都不管用。我们有一篇详细博客文章[如何为语音智能体而不是聊天机器人写系统提示词？](https://outcomeschool.com/blog/voice-agent-system-prompt)，解释了系统提示词如何要求简短直白的回复、按说话方式书写数字、一次只问一个问题、留意听错，以及在工具运行期间说一句简短的话。
- **通话中的工具调用：**来电者在线时，智能体常常要查询订单或预约时段。我们有一篇详细博客文章[语音 AI 智能体中的函数调用是如何工作的？](https://outcomeschool.com/blog/function-calling-in-voice-agents)，解释了 LLM 如何从来电者的话里挑选函数和入参、我们的代码如何执行并把结果发回，以及输入是语音时会有哪些变化，比如听错的值、危险操作前的确认和函数运行期间的沉默。
- **结构化输入：**日期、电话号码、订单号和地址必须完全正确，但来电者在嘈杂线路上随口说出来。我们有一篇详细博客文章[语音智能体如何处理日期、数字和地址等结构化输入？](https://outcomeschool.com/blog/structured-inputs-in-voice-agents)，解释了口语词如何转成书面值、LLM 如何填充每个字段、我们的代码如何校验值、智能体如何与来电者确认并清楚复述，以及处理日期、长数字、拼写和地址的技巧。
- **智能体如何说话：**纯文本会让 TTS 引擎去猜日期、数字、ID 和名字该怎么读、在哪里停顿。我们有一篇详细博客文章[SSML 如何控制语音智能体的说话方式？](https://outcomeschool.com/blog/speech-synthesis-markup-language-ssml)，解释了 SSML 标签如何控制停顿、语速、重音和发音、由我们的代码还是 LLM 来写标签，以及如何在回复流式输出时保持标签完整。
- **名字与品牌：**TTS 模型会根据拼写猜测稀有名字或新品牌的读法，而且经常猜错。我们有一篇详细博客文章[发音词典如何修正 TTS 念名字和品牌的方式？](https://outcomeschool.com/blog/pronunciation-dictionaries-for-tts)，解释了别名和音素规则如何给 TTS 提供每个词的准确读法、如何在 TTS 步骤前紧邻应用词典，以及它在哪些地方效果好、哪些地方会失败。
- **领域词汇：**STT 模型经常听错产品名、药材名和人名等稀有词，因为这些词在它学习过的语音里很少出现。我们有一篇详细博客文章[关键词增强如何帮助 ASR 识别领域词汇？](https://outcomeschool.com/blog/keyword-boosting-in-asr)，解释了少量关键词列表如何在解码时给这些词加分、加分如何逐个 Token 累加、如何选择合适的增强强度，以及它在哪些地方效果好、哪些地方会失败。
- **听错的信息：**STT 模型可能把“fifty”听成“fifteen”或把“N”听成“M”，而 LLM 无法知道文本是错的。我们有一篇详细博客文章[语音智能体如何确认并纠正听错的信息？](https://outcomeschool.com/blog/confirm-and-correct-in-voice-agents)，解释了智能体如何用置信度决定何时确认、何时使用显式或隐式确认、如何清楚复述数字和拼写，以及当来电者说“不”时如何只修正错误的部分。
- **长通话：**一通电话可能持续 30 分钟，每轮都把完整历史发给 LLM 会让每次回复更慢更贵，重要事实也会被埋没。我们有一篇详细博客文章[语音智能体如何在长通话中管理对话状态？](https://outcomeschool.com/blog/conversation-state-in-voice-agents)，解释了智能体如何逐词保留最近几轮、在后台总结更早的轮次、把确切事实保存在结构化状态中、跟踪通话阶段，并保存状态以便掉线后继续。
- **一通通话中有多个专用智能体：**一个带有长指令和大量工具的大智能体会混乱又迟缓，所以大型语音系统会把工作拆分给专用智能体，比如迎宾智能体、订单智能体和账单智能体。我们有一篇详细博客文章[语音 AI 系统中的多智能体交接是如何工作的？](https://outcomeschool.com/blog/multi-agent-handoffs-in-voice-ai)，解释了如何把交接作为工具描述给 LLM、我们的代码如何在同一通电话中切换当前智能体、上下文如何随通话传递、如何让来电者感觉切换顺畅，以及如何防止交接循环。
- **结束通话：**电话必须有意识地挂断。智能体挂得太早，来电者就得重拨；永远不挂，就会一直付费跟空气说话。我们有一篇详细博客文章[语音智能体如何决定何时结束通话？](https://outcomeschool.com/blog/call-ending-in-voice-agents)，解释了来电者挂断时智能体如何反应、对话完成后 LLM 如何推荐 `end_call` 工具、智能体如何等告别语播放完再挂线、静音和时限如何结束通话，以及我们的代码如何防止智能体过早挂断。
- **评估：**即使 LLM 写的每句话都完美，语音智能体也可能失败，因为 STT 可能听错一个词、TTS 可能念错名字，或者回复来得太晚。我们有一篇详细博客文章[如何评估语音 AI 智能体？](https://outcomeschool.com/blog/voice-agent-evaluation)，解释了我们对每通电话运行的五项检查（听、做、说、速度和轮次交接）、上线前如何用模拟来电者测试，以及上线后如何持续评估真实通话。
- **上线前测试：**每次改提示词或模型后都手动打给智能体，无法覆盖所有类型的来电者、口音和噪声级别。我们有一篇详细博客文章[模拟来电者如何自动测试语音智能体？](https://outcomeschool.com/blog/simulated-caller-testing)，解释了带人设和目标的 AI 来电者如何呼叫我们的智能体、每次测试通话如何用规则检查和 LLM 作为裁判打分、如何让来电者听起来像真人，以及如何在每次改动后运行同一套测试套件以发现回归问题。
- **生产环境指标：**语音智能体可能某个数字很好看却依然让来电者失望，比如高自助解决率掩盖了因挫败而挂断的来电者。我们有一篇详细博客文章[生产环境中的语音智能体要关注哪些指标？](https://outcomeschool.com/blog/voice-agent-metrics)，解释了我们跟踪的延迟百分位、词错误率、轮次交接、回答质量、语音质量、业务结果、可靠性和成本指标，以及如何从每通电话中采集这些指标。
- **排查一通糟糕的通话：**用户投诉时，投诉只告诉我们症状，而多个环节（STT、轮次检测、LLM、工具、TTS）都可能造成同样的症状。我们有一篇详细博客文章[如何用追踪和录音排查一通糟糕的语音智能体通话？](https://outcomeschool.com/blog/debugging-voice-agent-calls)，解释了双通道录音如何展示用户听到了什么、由跨度组成的追踪如何展示智能体每一步内部发生了什么、如何把两者对齐到同一时间线、如何找到第一个把正确输入变成错误输出的步骤，以及如何把这通糟糕的通话变成测试用例。
- **实时通话中的安全：**任何人都可以拨打公开号码，智能体一旦说出某句话，来电者就已经听到了，错误的回复或错误的操作都无法收回。我们有一篇详细博客文章[护栏如何保证语音智能体在实时通话中的安全？](https://outcomeschool.com/blog/voice-agent-guardrails)，解释了输入护栏如何拦截提示词注入并遮罩银行卡号、输出护栏如何在 TTS 之前逐句检查流式回复、操作护栏如何检查每次工具调用并要求验证和口头确认，以及规则检查、小型分类器和 LLM 裁判如何让这一切保持快速。

构建语音智能体有两大路线：**级联流水线**（STT -> LLM -> TTS），以及单个**语音到语音**模型，输入音频直接输出音频。我用表格列出关键差异，方便你理解。

| 方面                            | 级联流水线（STT -> LLM -> TTS） | 语音到语音模型                |
| ------------------------------- | -------------------------------- | -------------------------------- |
| 语音到语音延迟                  | 700 ms 到 1.2 s（经过深度优化）  | 300 ms 到 600 ms                 |
| 情绪与语气理解                  | 转成文本时丢失                   | 保留                             |
| 对所说内容的控制                | 完全可控，可先检查文本           | 有限                             |
| 护栏与脱敏                      | 容易                             | 困难                             |
| 工具调用                        | 成熟可靠                         | 支持，但不够成熟                 |
| 调试与评估                      | 容易，每个阶段都有转录           | 困难，只有音频输入和音频输出     |
| 每分钟成本                      | 更低                             | 更高                             |
| 最适合                          | 客服、银行、医疗                 | 陪伴、辅导、休闲助手             |

当我们需要可控性、合规、工具调用和低成本时，采用**级联流水线**。这是大多数商业场景的默认选择。当对话的自然感本身就是产品时，则采用**语音到语音**。

我们有一篇详细博客文章[级联与语音到语音：如何选择合适的语音智能体架构？](https://outcomeschool.com/blog/cascaded-vs-speech-to-speech)，还解释了半级联的中间路线，以及如何为我们的场景选对架构。

我们有一篇详细博客文章[半双工和全双工语音智能体有何区别？](https://outcomeschool.com/blog/half-duplex-vs-full-duplex-voice-agents)，解释了全双工模型如何同时听和说，以及它与使用打断（barge-in）的轮流式智能体相比如何。

我们有一篇详细博客文章[如何设计一个实时语音 AI 智能体](https://outcomeschool.com/blog/design-a-real-time-voice-ai-agent)，给出了完整的端到端设计，包括估算、架构、轮次检测、电话通信、扩展和边缘情况。

2026 年，语音 AI 出现在越来越多的产品中，从电话机器人到实时会议助手，因此上面的设计模式值得了解。

<a id="edge-ai-and-on-device-inference"></a>
### 边缘 AI 与端侧推理

现在，让我们换个角度。到目前为止，我们都假设模型运行在云端。但越来越多的应用直接在设备上运行小模型——手机、笔记本、手表、汽车。这就是**边缘 AI**。

例如：Apple Intelligence 在端侧运行一个小型基础模型来支撑许多功能；Gemini Nano 运行在 Pixel 手机上；Llama 3.2 1B 和 3B 专为边缘场景设计。

为什么要在设备上运行：

- **隐私：**数据从不离开设备。
- **延迟：**无需往返服务器。
- **成本：**没有 GPU 账单。
- **离线：**没有网络也能工作。

代价是：

- 边缘设备的内存和算力非常有限。我们使用 1B 到 8B 参数的[小型语言模型（SLM）](https://outcomeschool.com/blog/small-language-models-slms)，把它们大幅[量化](https://outcomeschool.com/blog/how-does-model-quantization-work)到 4 比特甚至 2 比特，并且常常通过[知识蒸馏](https://outcomeschool.com/blog/how-does-knowledge-distillation-work)从更大的模型中训练而来。
- 续航是实打实的约束。
- 更新必须通过 App 更新推送，而不是在服务器上发布模型。

一种常见模式是**混合 AI**：端侧小模型处理简单和私密请求，遇到困难或不涉及隐私的请求则回退到云端模型。Apple Intelligence 正是这样设计的。

```
        [ User's question ]
                |
                v
     [ Small model on the device ]
                |
        Can I handle this?
                |
        +-------+-------+
        |               |
       Yes              No
        |               |
        v               v
   [ Answer on     [ Send to the big
     the device ]    cloud model ]
```

可以看到，大多数问题直接在设备上得到快速且私密的解答，只有困难的问题才会上云。语音助手正是这样工作的：“设一个十分钟的计时器”从不触网，而“写一首关于季风的诗”则会走云端。断网时，设备仍然能处理简单任务，而不是彻底失效。我们有一篇详细博客文章[云端与端侧模型部署对比](https://outcomeschool.com/blog/cloud-vs-on-device-model-deployment)，对两者做了深入比较。

设备还可以在不泄露数据的情况下帮助训练模型。借助联邦学习，每台设备用本地数据训练共享模型，只回传学到的更新，绝不回传原始数据。我们有一篇详细博客文章[联邦学习如何在没有原始数据的情况下训练？](https://outcomeschool.com/blog/federated-learning)，逐步解释了这一点。

设计 AI 系统时，要问：工作负载中哪些部分可以在设备上运行？

<a id="guardrails-and-safety"></a>
