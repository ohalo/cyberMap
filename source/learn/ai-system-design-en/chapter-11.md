## Inference Server

In regular system design, a server runs our application code and returns a response.

In AI System Design, we have something called the **Inference Server**.

An inference server is a special kind of server that runs the LLM. It loads the model into the GPU memory and serves prediction requests. We have a detailed blog on [Model Serving](https://outcomeschool.com/blog/model-serving) that explains how serving works step by step.

Most teams do not write the inference server from scratch. They use famous open-source ones like:

- **[vLLM](https://outcomeschool.com/blog/how-does-vllm-work):** Most popular open-source inference server
- **TGI (Text Generation Inference):** Built by Hugging Face
- **[SGLang](https://outcomeschool.com/blog/how-does-sglang-work):** Very fast inference server
- **[TensorRT-LLM](https://outcomeschool.com/blog/how-does-tensorrt-llm-work):** Built by NVIDIA

When we use OpenAI or Anthropic API, we are not running the inference server. We are calling their inference server over the internet.

When we run our own LLM (like Llama or Mistral), we run vLLM or TGI on a GPU machine, and our backend calls this inference server.

So the architecture looks like below:

```
Client -> Backend Server -> Inference Server (with GPU) -> LLM
```

The inference server is the heaviest component of an AI system. It needs a GPU. GPUs are expensive. A single H100 GPU costs around $25,000 to $40,000 to buy (depending on the variant, like PCIe vs SXM, and vendor) or roughly $2 to $4 per hour to rent.

Here, the analogy is simple. A regular server is like a kitchen with a few cooks. An inference server is like a kitchen with one very expensive chef (the GPU). We do not want this chef sitting idle for even a second.

This is why in AI System Design, we put a lot of effort into:

- Making the GPU run at full capacity (so we do not waste money)
- Caching responses (so we do not call the GPU again and again)
- Routing cheap requests to cheap models

### Choosing an Inference Engine

Now, let's see which inference engine to use. There are four main inference engines we will see in production. Each one has a sweet spot.

- **[vLLM](https://outcomeschool.com/blog/how-does-vllm-work):** The most widely adopted, most community support, the broadest hardware support (NVIDIA, AMD, Intel, AWS Trainium). Famous for two big tricks - **[Paged Attention](https://outcomeschool.com/blog/paged-attention-in-llms)** (smarter GPU memory management for the KV cache) and **[continuous batching](https://outcomeschool.com/blog/continuous-batching-in-llms)** (keeping the GPU full by packing many requests together). We will explain both in detail later. Default choice for most teams. Up to 24x throughput over a naive deployment.
- **[SGLang](https://outcomeschool.com/blog/how-does-sglang-work):** A newer engine. Often higher throughput than vLLM on smaller models (7B to 8B) on H100, depending on the workload. Especially good for multi-turn conversations, structured outputs, and prefix-heavy pipelines like RAG, because it reuses the KV cache of a shared prefix across requests. The gap narrows on larger 70B+ models.
- **[TensorRT-LLM](https://outcomeschool.com/blog/how-does-tensorrt-llm-work):** NVIDIA's own engine. It prepares the model ahead of time for the exact GPU it will run on, instead of figuring things out on the fly. One of the fastest options for LLM inference on NVIDIA GPUs, but it ties us closely to the NVIDIA ecosystem. Best used when we are committed to NVIDIA infrastructure and need maximum throughput and lowest latency.
- **TGI (Text Generation Inference):** Once the default for self-hosting Hugging Face models. As of December 2025, Hugging Face moved TGI to maintenance mode and now points new deployments to vLLM or SGLang.
- **[llama.cpp](https://outcomeschool.com/blog/how-does-llama-cpp-run-llms-on-everyday-hardware):** Not a data center engine. It runs LLMs on everyday hardware like a laptop, a desktop, or a small server, by shrinking the model with [quantization](https://outcomeschool.com/blog/how-does-model-quantization-work) and sharing the work between the CPU and the GPU. It loads models stored in the [GGUF](https://outcomeschool.com/blog/how-does-gguf-work) format, which is a single self-contained file with everything needed to run the model. Tools like **[Ollama](https://outcomeschool.com/blog/how-does-ollama-work)** are built on top of it, so we can download and run a model locally with a single command.

Rule of thumb:

- Default to **vLLM**.
- Move to **SGLang** if our workload is multi-turn chat, structured output, or RAG (high prefix overlap across requests).
- Move to **TensorRT-LLM** only if we are NVIDIA-only and the extra speed is worth the lock-in.
- Use **llama.cpp** when we want to run the model locally, on a single machine, or on the edge.

Now, we know which inference engine to use based on our use case.
