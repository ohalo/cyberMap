## 推理服务器

在普通系统设计中，服务器运行我们的应用代码并返回响应。

在 AI 系统设计中，我们有一个叫做**推理服务器（Inference Server）**的东西。

推理服务器是一种运行 LLM 的特殊服务器。它把模型加载到 GPU 内存中，并对外提供预测请求服务。我们有一篇详细博客讲解[模型服务（Model Serving）](https://outcomeschool.com/blog/model-serving)，一步步解释服务是如何工作的。

大多数团队不会从零编写推理服务器。他们使用著名的开源方案，例如：

- **[vLLM](https://outcomeschool.com/blog/how-does-vllm-work)：** 最流行的开源推理服务器
- **TGI（Text Generation Inference）：** 由 Hugging Face 打造
- **[SGLang](https://outcomeschool.com/blog/how-does-sglang-work)：** 非常快的推理服务器
- **[TensorRT-LLM](https://outcomeschool.com/blog/how-does-tensorrt-llm-work)：** 由 NVIDIA 打造

当我们使用 OpenAI 或 Anthropic 的 API 时，我们并没有运行推理服务器。我们只是通过互联网调用它们的推理服务器。

当我们运行自己的 LLM（比如 Llama 或 Mistral）时，我们在一台 GPU 机器上运行 vLLM 或 TGI，然后由我们的后端调用这个推理服务器。

所以架构看起来如下：

```
Client -> Backend Server -> Inference Server (with GPU) -> LLM
```

推理服务器是 AI 系统中最重的组件。它需要 GPU。GPU 很贵。一块 H100 GPU 的购买价格约为 25,000 到 40,000 美元（取决于型号，比如 PCIe 版与 SXM 版，以及厂商），或者租用大约每小时 2 到 4 美元。

这里的比喻很简单。普通服务器就像一个有几位厨师的厨房。推理服务器则像一个只有一位极其昂贵的厨师（GPU）的厨房。我们可不想让这位厨师哪怕闲置一秒钟。

这就是为什么在 AI 系统设计中，我们会在以下方面投入大量精力：

- 让 GPU 满负荷运行（这样才不浪费钱）
- 缓存响应（这样就不必一次又一次地调用 GPU）
- 把廉价请求路由到廉价模型

<a id="choosing-an-inference-engine"></a>
### 选择推理引擎

现在，来看看该用哪个推理引擎。我们会看到四种主要的推理引擎用于生产环境。每一种都有自己的最佳适用场景。

- **[vLLM](https://outcomeschool.com/blog/how-does-vllm-work)：** 采用最广泛、社区支持最多、硬件支持最广（NVIDIA、AMD、Intel、AWS Trainium）。以两大绝技闻名——**[分页注意力（Paged Attention）](https://outcomeschool.com/blog/paged-attention-in-llms)**（为 KV 缓存提供更智能的 GPU 内存管理）和**[连续批处理（continuous batching）](https://outcomeschool.com/blog/continuous-batching-in-llms)**（通过把许多请求打包在一起来让 GPU 保持满载）。我们后面会详细解释这两者。它是大多数团队的默认选择。相比朴素部署，吞吐量最高可达 24 倍。
- **[SGLang](https://outcomeschool.com/blog/how-does-sglang-work)：** 一个较新的引擎。在 H100 上处理较小模型（7B 到 8B）时，其吞吐量往往高于 vLLM，具体取决于工作负载。它尤其适合多轮对话、结构化输出，以及像 RAG 这类前缀密集的流水线，因为它能跨请求复用共享前缀的 KV 缓存。在更大的 70B 以上模型上，差距会缩小。
- **[TensorRT-LLM](https://outcomeschool.com/blog/how-does-tensorrt-llm-work)：** NVIDIA 自家的引擎。它会针对将要运行的确切 GPU 提前为模型做好准备，而不是临场再摸索。这是在 NVIDIA GPU 上进行 LLM 推理的最快方案之一，但它会把我们紧紧绑定在 NVIDIA 生态里。最适合我们已经确定使用 NVIDIA 基础设施、并且需要最大吞吐量和最低延迟的场景。
- **TGI（Text Generation Inference）：** 曾经是自托管 Hugging Face 模型的默认选择。截至 2025 年 12 月，Hugging Face 已将 TGI 转入维护模式，现在把新部署指向 vLLM 或 SGLang。
- **[llama.cpp](https://outcomeschool.com/blog/how-does-llama-cpp-run-llms-on-everyday-hardware)：** 不是数据中心级引擎。它通过[量化（quantization）](https://outcomeschool.com/blog/how-does-model-quantization-work)缩小模型，并在 CPU 和 GPU 之间分担工作，从而让 LLM 能运行在普通硬件上，比如笔记本、台式机或小型服务器。它加载以 [GGUF](https://outcomeschool.com/blog/how-does-gguf-work) 格式存储的模型，这是一个自包含的单文件，包含了运行模型所需的一切。[Ollama](https://outcomeschool.com/blog/how-does-ollama-work) 等工具就构建在它之上，因此我们可以用一条命令在本地下载并运行模型。

经验法则：

- 默认选 **vLLM**。
- 如果工作负载是多轮聊天、结构化输出或 RAG（请求之间前缀高度重叠），就改用 **SGLang**。
- 只有当我们只用 NVIDIA、且额外的速度值得被生态锁定所抵消时，才改用 **TensorRT-LLM**。
- 当我们想在本地、单机或边缘侧运行模型时，用 **llama.cpp**。

现在，我们已经知道如何根据用例选择推理引擎了。

<a id="ai-hardware-gpu-tpu-and-lpu"></a>
