## 微调基础设施

有时候，提示词和 RAG 还不够。我们需要教会模型新的行为。

为此，我们对该模型进行[**微调**](https://outcomeschool.com/blog/how-does-fine-tuning-work)。我们拿一个基础模型（比如 Llama 8B），用我们自己的数据进一步训练它。

一个简单的判断方法：**RAG 给模型带来新知识。微调给模型带来新行为**（一种格式、一种语气、一项狭窄的技能）。如果问题是"模型不知道我们的数据"，就用 RAG。如果问题是"即使给了很好的提示词，模型的行为也不符合我们的期望"，就考虑微调。

微调需要一套独立的基础设施：

<a id="training-cluster"></a>
### 训练集群

一堆通过高速网络连接的 GPU 机器。使用张量并行和流水线并行，在大量 GPU 上训练大模型。我们有一篇详细的博客介绍[分布式训练是如何工作的？](https://outcomeschool.com/blog/distributed-training)。

<a id="training-data-pipeline"></a>
### 训练数据管道

我们收集训练数据，清洗它，去重，并把它转换成正确的格式。这本身就是一项大工程。糟糕的数据会得到糟糕的微调模型。

<a id="experiment-tracking"></a>
### 实验跟踪

我们尝试许多使用不同超参数的微调运行。我们用 Weights & Biases 或 MLflow 之类的工具跟踪每一次运行。

<a id="model-registry"></a>
### 模型注册表

训练完成后，我们带上版本号保存模型。推理服务器可以拉取正确的版本。我们有一篇详细的博客介绍[模型注册表是如何工作的？](https://outcomeschool.com/blog/model-registry)，解释了它如何跟踪每一个模型版本及其血缘关系。

<a id="evaluation"></a>
### 评估

在部署微调模型之前，我们让它跑一遍评估流程，确保它确实变好了。

使用的工具：Hugging Face TRL、Axolotl、LLaMA Factory、Unsloth。

对大多数应用来说，我们不需要微调。提示词加 RAG 就够了。我个人认为，很多团队过早地求助于微调，而其实更好的提示词、更好的检索或更强的基础模型本可以用一小部分精力就解决问题。只有当任务非常狭窄且我们拥有大量高质量训练数据时，微调才值得。

一个流行的中间方案是 **[LoRA (Low-Rank Adaptation)](https://outcomeschool.com/blog/lora-low-rank-adaptation-of-llms)**。它不是微调模型的所有权重（那很昂贵），而是冻结原始权重，只在上面训练一小组额外的"适配器"权重。适配器非常小——有时还不到模型总大小的 1%。这让微调变得便宜得多、快得多，而且我们可以为不同任务保留多个 LoRA 适配器，在推理时切换它们。如今大多数生产环境的微调都使用 LoRA 或类似 QLoRA 的变体。

要动手学习微调、PEFT、LoRA、QLoRA、量化、知识蒸馏和 SLM，可以看看 Outcome School 的 [AI 与机器学习课程](https://outcomeschool.com/program/ai-and-machine-learning)。

<a id="inference-optimization"></a>
