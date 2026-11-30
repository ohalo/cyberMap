## Fine-Tuning Infrastructure

Sometimes, prompting and RAG are not enough. We need to teach the model new behavior.

For that, we [**fine-tune**](https://outcomeschool.com/blog/how-does-fine-tuning-work) the model. We take a base model (like Llama 8B) and train it further on our own data.

A simple way to decide: **RAG gives the model new knowledge. Fine-tuning gives the model new behavior** (a format, a tone, a narrow skill). If the problem is "the model does not know our data", use RAG. If the problem is "the model does not behave the way we want even with good prompts", consider fine-tuning.

Fine-tuning needs a separate infrastructure:

### Training Cluster

A bunch of GPU machines connected over a fast network. Tensor and pipeline parallelism are used to train big models across many GPUs. We have a detailed blog on [How does distributed training work?](https://outcomeschool.com/blog/distributed-training).

### Training Data Pipeline

We collect training data, clean it, deduplicate it, and convert it into the right format. This is itself a big job. Bad data gives a bad fine-tuned model.

### Experiment Tracking

We try many fine-tuning runs with different hyperparameters. We track each run with tools like Weights & Biases or MLflow.

### Model Registry

After training, we save the model with a version. The inference server can pull the right version. We have a detailed blog on [How does a Model Registry work?](https://outcomeschool.com/blog/model-registry) that explains how it tracks every model version and its lineage.

### Evaluation

Before deploying the fine-tuned model, we run it through the eval pipeline to make sure it actually got better.

Tools used: Hugging Face TRL, Axolotl, LLaMA Factory, Unsloth.

For most apps, we do not need to fine-tune. Prompting plus RAG is enough. I personally believe that most teams reach for fine-tuning too early, when better prompting, better retrieval, or a stronger base model would have solved the problem with a fraction of the effort. Fine-tuning is only worth it when we have a very narrow task and lots of high-quality training data.

A popular middle ground is **[LoRA (Low-Rank Adaptation)](https://outcomeschool.com/blog/lora-low-rank-adaptation-of-llms)**. Instead of fine-tuning all the weights of the model (which is expensive), LoRA freezes the original weights and trains only a small set of extra "adapter" weights on top. The adapters are tiny - sometimes less than 1% of the total model size. This makes fine-tuning much cheaper and faster, and we can keep multiple LoRA adapters for different tasks and swap them at inference time. Most production fine-tuning today uses LoRA or a variant like QLoRA.

To learn Fine-tuning, PEFT, LoRA, QLoRA, Quantization, Knowledge Distillation, and SLMs hands-on, check out the [AI and Machine Learning Program](https://outcomeschool.com/program/ai-and-machine-learning) by Outcome School.
