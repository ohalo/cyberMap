## Embeddings Pipeline

For RAG and semantic search, we need to embed lots of documents.

If we have a million documents and each one has 10 chunks, we have 10 million embeddings to compute. This is a big batch job.

The embedding pipeline looks like below:

```
Source Data (S3, DB, web)
    |
    v
Chunker (split documents into smaller pieces)
    |
    v
Embedding Model (compute embedding for each chunk)
    |
    v
Vector DB (store embeddings with metadata)
```

This pipeline runs as a batch job in the background. We use:

- Apache Spark or Dask (frameworks for processing huge datasets across many machines in parallel) for very large data
- A worker queue like Celery (for Python) or BullMQ (for Node.js) for medium data
- A simple script for small data

We also handle re-embedding:

- When the source document changes, we re-embed the changed chunks.
- When we change the embedding model, we re-embed everything.

A good embedding pipeline is incremental. It only processes what is new or changed, not the whole dataset every time.

### Choosing an Embedding Model

Now, let's pick the right embedding model. We have a detailed blog on [How does an embedding model work?](https://outcomeschool.com/blog/embedding-model) that explains how it turns text into a vector. The embedding model decides the quality of our retrieval. A bad embedding model means even the best vector DB returns junk. Common production options in 2026:

- **Voyage AI (Voyage 4 Large):** Currently near the top of the leaderboard for English RAG quality. Uses a Mixture-of-Experts (MoE) architecture, which keeps serving cost meaningfully lower than comparable dense models. Most serious RAG teams move to Voyage when retrieval quality matters more than cost.
- **OpenAI (text-embedding-3-small / 3-large):** Cheap, simple, and good enough for most apps. text-embedding-3-small is the cheapest viable option from a major provider at $0.02 per million tokens.
- **Cohere (embed-v4):** Strong multilingual support across 100+ languages. Now multimodal (text + images), so we can embed text and images into the same space. Has task-typed embeddings (search query, search document, classification, clustering) that let us optimize for our specific task. Also supports Matryoshka dimensions out of the box.
- **Gemini Embedding 2:** Natively multimodal (text, images, video, audio, and PDFs all map into one shared embedding space). Strong quality, well-priced, default 3072-dim with truncation support down to 768 / 1536.
- **BGE / Jina (open-source):** When we want to self-host or care about data privacy. BGE-M3 and Jina v5 are the popular picks.

### Matryoshka Embeddings

A useful trick worth knowing. **Matryoshka embeddings** are trained so that we can truncate them to a smaller dimension without retraining. So we can store the full 3072-dimensional embedding once, but at query time use only the first 256 or 512 dimensions for a fast first-pass search, and then re-rank with the full vector.

This gives us a memory-vs-quality knob without having to maintain two embedding models. OpenAI text-embedding-3 and Cohere both support this.

A good rule: pick the embedding model based on the task type, the language, the budget, and the privacy needs. Switching the embedding model means re-embedding everything, so this decision has gravity.
