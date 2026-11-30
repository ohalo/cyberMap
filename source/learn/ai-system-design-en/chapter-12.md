## AI Hardware: GPU, TPU, and LPU

The inference engine is the software. But the software runs on a chip, and the chip decides a lot of our speed and our cost. So, before jumping into latency, we must know the three chips that come up again and again in AI System Design.

- A **CPU** is a general worker. It can do almost anything, but it does only a few things at a time.
- A **[GPU](https://outcomeschool.com/blog/how-does-a-gpu-work-for-deep-learning)** is a huge team of workers. It was made for graphics, and later we found that it is also very good at the heavy parallel math that machine learning needs. This is why NVIDIA powers almost all of modern AI.
- A **[TPU](https://outcomeschool.com/blog/how-does-a-google-tpu-work)** (Tensor Processing Unit) is Google's own chip built for one main job: doing the math that machine learning needs, and doing it very fast. **TPU = Tensor + Processing + Unit**, where a tensor is just a grid of numbers.
- An **[LPU](https://outcomeschool.com/blog/how-does-an-lpu-work)** (Language Processing Unit) is a specialist chip, introduced by Groq, built for one single job: running a large language model that is already trained, and producing text as fast as possible.

Here, the most important lesson is this: **while an LLM writes the answer, the bottleneck is memory, not math.** To produce every single token, the chip must read the full model weights from memory. A GPU keeps the weights in HBM (High Bandwidth Memory), which sits next to the chip. An LPU keeps the weights in SRAM, inside the chip itself, so the data does not have to travel.

Let me tabulate the differences between a GPU and an LPU for your better understanding.

| Point                   | GPU                                       | LPU                                      |
| ----------------------- | ----------------------------------------- | ---------------------------------------- |
| Built for               | Any parallel math, training and inference | Running a trained language model         |
| Where the weights live  | HBM, next to the chip                     | SRAM, inside the chip                    |
| Memory speed            | Around 3 TB per second                    | Around 80 TB per second                  |
| Memory size per chip    | Tens of GB                                | Around 230 MB                            |
| Chips for a large model | A few                                     | Hundreds                                 |
| Speed for a single user | Moderate                                  | Very high                                |
| Batching                | Needed to get good total output           | Not needed to get good speed             |
| Training support        | Yes                                       | No                                       |
| Flexibility             | Very high                                 | Low, everything is planned ahead of time |

So, based on our use case:

- **Use a GPU** when we are training a model, experimenting often, running many different kinds of models, or running a large batch job where nobody is waiting for the output. This is the default for most teams.
- **Use a TPU** when we are on Google Cloud and running large training or inference jobs that fit the TPU software stack.
- **Use an LPU** when the model is fixed and already trained, and the speed of the answer is what our users actually feel. Chat, voice, agents, and reasoning models fall in this bucket.

The bigger lesson goes beyond one chip. Once a workload becomes memory bound, the win comes from moving data less, not from computing more. We will see this same idea again in prefill vs decode, KV Cache, and [Flash Attention](https://outcomeschool.com/blog/decoding-flash-attention).
