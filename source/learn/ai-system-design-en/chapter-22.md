## RAG (Retrieval Augmented Generation)

LLMs do not know our company data. They were trained on public data with a cutoff date.

If a user asks our chatbot "What is the refund policy of our store?", the LLM does not know.

To solve this, we use **RAG (Retrieval Augmented Generation)**.

**RAG = Retrieval + Augmented + Generation.** The idea is simple:

1. **Retrieval:** Find the relevant pieces of our private data using a vector search.
2. **Augmented:** Add those pieces into the prompt as context.
3. **Generation:** Let the LLM generate the answer using that context.

We have a detailed blog on [How does RAG work?](https://outcomeschool.com/blog/retrieval-augmented-generation-rag) that explains the full flow step by step.

Let's see the flow.

**Step 1: Indexing (offline, done once)**

- We take all our documents (PDFs, web pages, knowledge base).
- We chunk them into smaller pieces (say 500 tokens each).
- We compute the embedding of each chunk using an embedding model.
- We store all these embeddings in a Vector DB along with the original text.

**Step 2: Query time (online, done for every user query)**

- User asks "What is the refund policy?"
- We compute the embedding of the question.
- We search the Vector DB for the top 5 most similar chunks.
- We put those chunks into the prompt: "Here is some context. Answer based on this. Context: [chunks]. Question: What is the refund policy?"
- We send this to the LLM.
- The LLM gives the answer based on our private context.

The architecture looks like below:

```
Indexing (offline)
Documents -> Chunker -> Embedding Model -> Vector DB

Query (online)
User -> Backend -> Embedding Model -> Vector DB (top-k chunks)
                                              |
                                              v
                       LLM <- (Prompt + chunks)
                        |
                        v
                     Response
```

The best way to think about RAG is with a real-world analogy. Suppose we want to find an answer in a big library. **Standard RAG is like a librarian who fetches one book.** We hand over the question. The librarian picks the book that matches the words best, gives it to us, and the LLM reads it to write the answer. One shot. Done.

The librarian flow is fast but cannot adapt to the question. For more complex questions that need many steps, we need a researcher instead of a librarian. That is **[Agentic RAG](https://outcomeschool.com/blog/agentic-rag)**, where an [AI Agent](https://outcomeschool.com/blog/ai-agent) drives the retrieval process and decides every step. We will see Agentic RAG in detail below.

RAG is the most popular architecture for AI products today. ChatGPT search, Perplexity, customer support bots, code assistants - all of them use RAG in some form.

### Document Parsing and Ingestion

Now, let's discuss the part that most RAG tutorials skip: getting clean text out of real-world documents. In production, our source data is rarely clean Markdown. It is PDFs, scanned images, slides, web pages, spreadsheets, Word documents, and emails.

If we feed messy text into the pipeline, no amount of clever retrieval can save us. The model can only answer from what it was given.

A real document parsing pipeline does the following:

- **Format detection:** Figure out what kind of file this is (PDF, image, HTML, DOCX, audio, etc.).
- **Layout-aware parsing:** Preserve headings, lists, columns, and reading order. A two-column PDF naively flattened becomes nonsense.
- **OCR (Optical Character Recognition):** For scanned PDFs and images, convert pixels to text. Quality depends on image clarity, font, language, and skew, so preprocessing (deskewing, denoising) matters as much as the OCR engine. We have a detailed blog on [How does OCR with Deep Learning work?](https://outcomeschool.com/blog/optical-character-recognition-ocr).
- **Table extraction:** Tables are the single hardest part. We want to keep cell boundaries and headers, often emitting HTML or a row/column model instead of flattening the table into prose. Tables usually carry the most valuable data, so this step is critical.
- **Image and figure handling:** Caption images, run a vision model to describe charts, store the image in blob storage, and link it from the chunk.
- **Metadata enrichment:** Add document title, author, date, source URL, page number, section heading. This metadata becomes filters for retrieval later.

A common pattern is **confidence-based routing**: high-confidence parses flow straight through, medium-confidence get flagged for spot-check, low-confidence go to manual review.

Tools used: Unstructured, LlamaParse, Mistral OCR, Nemotron Doc Pipeline, AWS Textract, Azure Document Intelligence.

In real RAG projects, 60% to 80% of the engineering effort goes into this step. We must build the document pipeline with the same care we give to the LLM call itself.

### Chunking Strategies

The way we cut documents into chunks decides the quality of RAG. A **chunk** is a small piece of text that we cut out from a bigger document. We have a detailed blog on [Chunking Strategies for RAG](https://outcomeschool.com/blog/chunking-strategies-for-rag) that explains each strategy with examples.

If chunks are too big, the LLM gets too much noise. If chunks are too small, we lose context and the chunks do not make sense on their own.

Common chunking strategies:

- **Fixed-size chunking:** Cut every 500 tokens. Simple but breaks sentences in the middle.
- **Sentence-based chunking:** Cut at sentence boundaries. Better for natural reading.
- **Recursive chunking:** Try to cut on big breaks first (paragraph), then medium (sentence), then small (word).
- **Semantic chunking:** Use embeddings to detect topic shifts and cut there. Best quality but slowest.
- **Document-structure chunking:** For code, cut at function boundaries. For markdown, cut at headings.

**Chunk overlap** means we repeat the last few lines of one chunk at the start of the next chunk, so that an idea cut at the boundary still appears whole in at least one chunk. A common setting is an overlap of about 10 to 20 percent of the chunk size. So, for a chunk of 500 tokens, an overlap of 50 to 100 tokens works well.

The right chunk size depends on the kind of answer:

- **Short and factual answers** (FAQ pages, product catalogues): small chunks of about 200 to 300 tokens.
- **Explanations and procedures** (policy handbooks, technical docs): medium chunks of about 500 to 800 tokens. This is the safe default for most projects.
- **Long reasoning and narratives** (research papers, legal contracts, meeting transcripts): larger chunks of about 1000 to 1500 tokens.

We start with the default and then tune it with evals on our own data.

Even with good chunking, a chunk can lose its context. A chunk that says "Revenue grew by 3% over the previous quarter" does not tell us which company or which quarter it is about. To fix this, we use **Contextual Retrieval**: before storing each chunk, an LLM writes a short note that explains where the chunk comes from, and we add that note to the chunk before computing its embedding and its BM25 index. We have a detailed blog on [How does Contextual Retrieval work?](https://outcomeschool.com/blog/how-does-contextual-retrieval-work)

### Hybrid Search

Vector search is great at finding meaning. But it is bad at exact-match queries like "Order ID 12345" or "Section 4.2.1".

For exact-match, the old keyword search ([**BM25**](https://outcomeschool.com/blog/bm25) - Best Matching 25) is much better. Keyword search finds documents fast using an inverted index, which maps each word to the list of documents that contain it. We have a detailed blog on [How does an Inverted Index work?](https://outcomeschool.com/blog/inverted-index).

BM25 is a sparse method: one position per word, almost all zeros. Vector search uses dense embeddings: a fixed number of positions, all non-zero. We have a detailed blog on [How do sparse and dense embeddings differ?](https://outcomeschool.com/blog/sparse-vs-dense-embeddings)

So in production RAG, we use [**Hybrid Search**](https://outcomeschool.com/blog/how-does-hybrid-search-work): run both vector search and BM25, combine the scores, and return the best results from both.

The two lists have scores on different scales, so we cannot just add them. A popular way to merge them is **Reciprocal Rank Fusion (RRF)**, which ignores the raw scores and only uses the position of each chunk in each list. A chunk that ranks high in both lists ends up at the top.

Tools like Elasticsearch, OpenSearch, Weaviate, and Qdrant support hybrid search natively.

### Query Transformation with HyDE

There is one more problem in retrieval. The user's question and the real answer often look very different. A question is short and question-like. The answer in our documents is long and answer-like. So, their embeddings do not always sit close together.

So, here comes [**HyDE**](https://outcomeschool.com/blog/how-does-hyde-work) into the picture.

**HyDE stands for Hypothetical Document Embeddings. It is a technique where we first ask the AI model to write a fake answer to the question, and then we search using that fake answer instead of the question.**

HyDE = Hypothetical + Document + Embeddings. The core idea is simple: an answer looks like an answer. So, if we want to find a real answer, we must search using something that looks like an answer.

We do not show this fake answer to the user. We do not even trust that it is correct. We only use it as a better search key. The final answer is still written from the real documents.

Just for the sake of understanding, let's say closeness is measured from 0 to 1:

- Question embedding compared to the real answer chunk: closeness is 0.55.
- Fake answer embedding compared to the real answer chunk: closeness is 0.88.

Here, we can notice that the fake answer is much closer to the real answer, so the search picks the correct chunk more easily.

**Advantage:** Better chunks for short, vague, or technical questions, with no extra training.

**Disadvantage:** One extra LLM call, which means more latency and more cost. The fake answer can also drift off topic.

A good practice is to test both plain search and HyDE on the same set of questions, and keep the one that finds better chunks for our data.

HyDE is not the only way to transform the query. With **Query Rewriting**, an LLM rewrites the user's question into a clear, standalone search query before retrieval, which helps a lot with follow-up and vague questions. With **Multi-Query Retrieval**, an LLM generates several versions of the question from different angles, we search with each of them, and we merge the results using Reciprocal Rank Fusion (RRF). We have a detailed blog on [How do Query Rewriting and Multi-Query Retrieval work?](https://outcomeschool.com/blog/how-do-query-rewriting-and-multi-query-retrieval-work)

### Reranking

The first retrieval is fast but not very accurate. We pull, say, the top 50 chunks. Then we use a smaller, slower, but very accurate model called a [**reranker**](https://outcomeschool.com/blog/how-does-a-reranker-work) to score these 50 chunks again. We keep only the top 5.

A reranker is usually a **cross-encoder** model. The difference from regular vector search is simple. Vector search encodes the question and the chunk separately and then compares the two vectors - this is fast but a bit shallow. A cross-encoder feeds the question and the chunk together into the model and produces a single relevance score - this is slower but much more accurate because the model can directly compare the words in the question against the words in the chunk.

The two-stage funnel looks like below:

```
              User Question
                   |
                   v
      +---------------------------+
      |  Stage 1: Retrieval       |
      |  (vector + BM25)          |
      |  Fast, cheap, ~ok recall  |
      +-------------+-------------+
                    |
                    | top 50 chunks
                    v
      +---------------------------+
      |  Stage 2: Reranker        |
      |  (cross-encoder model)    |
      |  Slower, very accurate    |
      +-------------+-------------+
                    |
                    | top 5 chunks
                    v
                   LLM
```

This two-stage retrieval (cheap retrieval + accurate reranking) is the standard for high-quality RAG. Stage 1 casts a wide net cheaply. Stage 2 picks the best ones precisely.

Examples of rerankers: Cohere Rerank, BGE Reranker, Jina Reranker.

A reranker is one of the simplest changes that gives a big jump in RAG quality. It also helps with the Lost in the Middle problem (we will see it soon), because sending 5 good chunks is better than sending 50 average ones.

### ColBERT and Late Interaction

Now, the following question arises. The cross-encoder reranker is accurate but slow. Vector search is fast but blunt, because it squeezes a whole passage into one single vector and loses word-level detail. Can we get both?

So, here comes [**ColBERT**](https://outcomeschool.com/blog/decoding-colbert) to the rescue. ColBERT keeps **one vector per token** instead of one vector per passage, and matches them with a cheap step called **late interaction**.

```
  1. Cross-encoder  (accurate, slow)

     query + document together  ->  BERT  ->  score
     BERT runs once per pair, nothing can be stored ahead of time


  2. Single-vector dual encoder  (fast, blunt)

     query     ->  BERT  ->  [ one vector ]
                                          >--  one dot product  ->  score
     document  ->  BERT  ->  [ one vector ]


  3. Late interaction, ColBERT  (accurate and fast)

     query     ->  BERT  ->  [ v1  v2  v3 ]
                                          >--  MaxSim  ->  score
     document  ->  BERT  ->  [ v1  v2  v3  v4  v5 ]
```

Here, we can see the difference clearly. Because the document is encoded without seeing the query, every document's vectors can be computed once, offline. At query time, each query token finds its best matching document token (this is called **MaxSim**), and the scores are added up.

The price is storage. A 100-token passage needs 100 vectors instead of 1, which is 100 times more storage. So, ColBERT buys its accuracy with disk space. We use it as a strong reranker, or for end-to-end retrieval when quality matters more than storage cost.

### Agentic RAG

Standard RAG works for simple questions. But the moment the question gets harder, it breaks down. The librarian only knows how to match words. The librarian cannot think, cannot ask follow-up questions, and cannot decide where to look.

Standard RAG fails when:

- **Multi-hop questions:** "What was the Q4 revenue of the company that acquired Acme in 2023?" - one retrieval cannot answer this.
- **Ambiguous queries:** "What about the new policy?" - the system has no idea which policy.
- **Multiple data sources:** Some questions need a SQL database, some need a vector store, some need a live web search.
- **Bad retrieval quality:** The top retrieved chunks are not relevant. Standard RAG does not know this and just passes them to the LLM.

So, here comes [**Agentic RAG**](https://outcomeschool.com/blog/agentic-rag) to the rescue. We replace the librarian with a researcher.

In simple words:

**Agentic RAG = RAG + an AI Agent that controls the retrieval steps.**

In Agentic RAG, the agent decides every step:

- Does this question even need retrieval?
- Which tool or data source should we use?
- What should the search query look like?
- Are the retrieved chunks good enough to answer?
- Should we retrieve again with a better query?
- Should we combine results from multiple sources?
- When can we stop and write the final answer?

The Agentic RAG loop:

```
User Question
     |
     v
+------------------+
|    AI Agent      |
|   (the LLM)      |
+------------------+
     |
     | thinks: "Do I need to retrieve?
     |          Which tool? What query?"
     v
+------------------+
|  Retrieval Tool  |
|  (vector / SQL / |
|   web / graph)   |
+------------------+
     |
     | returns chunks
     v
+------------------+
|    AI Agent      |
|   evaluates:     |
|  "Good enough?"  |
+------------------+
     |
     +--- No  --> retrieve again with a new query
     |
     +--- Yes --> generate the final answer
```

Common patterns of Agentic RAG: **[ReAct-style RAG](https://outcomeschool.com/blog/react-agent)** (think, act, observe loop), **Self-RAG** (the agent grades its own retrievals), and **Corrective RAG (CRAG)** (the agent recommends a fallback source when the main retrieval is bad).

The trade-off is real: Agentic RAG has higher latency, higher cost, and is harder to debug. We use Agentic RAG only when standard RAG cannot do the job.

Let me tabulate the differences between Standard RAG and Agentic RAG for your better understanding so that you can decide which one to use based on your use case.

| Aspect                            | Standard RAG                | Agentic RAG                       |
| --------------------------------- | --------------------------- | --------------------------------- |
| Flow                              | Fixed pipeline              | Dynamic loop                      |
| Number of retrievals              | One                         | Many, as needed                   |
| Tools used                        | One (usually vector search) | Many (vector, SQL, web, and etc.) |
| Query rewriting                   | No                          | Yes                               |
| Quality check on retrieved chunks | No                          | Yes                               |
| Multi-hop questions               | Cannot handle               | Can handle                        |
| Latency                           | Low                         | Higher                            |
| Cost                              | Low                         | Higher                            |
| Complexity to build               | Simple                      | More complex                      |

### GraphRAG

Now, let's move to a more advanced form of RAG. Vector RAG is great when the answer lives in one chunk. It struggles when the answer requires connecting facts across many chunks. For questions like "How are these two people connected?" or "What policies apply to all products in this category?", vector search just pulls a few related chunks and the LLM has to guess the connections.

So, here comes [**GraphRAG**](https://outcomeschool.com/blog/graphrag) to the rescue. It solves this problem by building a **knowledge graph** from the corpus first.

In simple words:

**[GraphRAG](https://outcomeschool.com/blog/graphrag) = Knowledge Graph + RAG. Retrieve relationships, not just chunks.**

The flow has two stages.

**Stage 1: Indexing (offline)**

- Read every document.
- Use an LLM to extract **entities** (people, products, places, concepts) and **relationships** (who works for whom, what is part of what).
- Store these in a graph database (Neo4j, Memgraph) along with the original text chunks.
- Optionally, group entities into **communities** and generate community summaries.

**Stage 2: Query time**

- The user asks a question.
- We extract the entities mentioned in the question.
- We traverse the graph to find related entities, paths, and community summaries.
- We pass those (plus relevant text chunks) to the LLM as context.

A small example of a knowledge graph extracted from a corpus looks like below:

```
                +-----------+
                | Jane Doe  |
                +-----------+
                      |
                      | is_CEO_of
                      v
                +-----------+      acquires       +-----------+
                |  Globex   | -----------------> |   Acme    |
                |           |     (in 2023)      +-----------+
                +-----------+
                      |
                      | has_report
                      v
                +-----------+
                | Q4 2023   |
                | revenue   |
                +-----------+

Question: "Q4 revenue of the company that acquired Acme in 2023?"
Traversal: Acme <- (acquires) <- Globex -> (has_report) -> Q4 2023 revenue
```

The arrows read in active voice: Globex `acquires` Acme, Globex `has_report` Q4 2023 revenue, Jane Doe `is_CEO_of` Globex. To answer the question, we walk **backward** along the `acquires` edge from Acme (which gives us Globex), then **forward** along the `has_report` edge (which gives us Q4 2023 revenue).

Vector RAG would never make this connection in a single retrieval. GraphRAG walks the edges and finds the answer by following the relationships.

GraphRAG is much better at:

- Multi-hop questions ("What was the Q4 revenue of the company that acquired Acme?")
- Holistic summaries ("What are the main themes in this dataset?")
- Entity-centric queries ("Show me everything related to Customer X")

The trade-off: GraphRAG is much more expensive to index (every document goes through LLM extraction) and harder to update incrementally. We use it when relationships matter and the data is fairly stable.

Microsoft Research's GraphRAG project is the most well-known implementation. Other tools: LlamaIndex Knowledge Graph Index, Neo4j LLM Graph Builder.

In short:

- **Vector RAG** is best for "find the chunk that talks about X".
- **GraphRAG** is best for "explain how X, Y, and Z are connected".

In production, the two are often used together.

### Vectorless RAG

Now, let's see the opposite direction. Vector RAG has some real problems:

- **Chunking breaks the meaning.** "Dental treatment is covered" can land in one chunk, and "All treatments in Chapter 3 apply only after a waiting period of one year" in another. The system picks the first one and gives a confidently wrong answer.
- **Similar is not the same as correct.** In "Which policy does **not** cover dental treatment?", the tiny word "not" barely moves the numbers.
- **Special words and numbers suffer.** `Clause 14.2.b` and `Clause 14.3.b` look almost identical to an embedding model.
- **We cannot explain the result.** When a wrong chunk is picked, the vector database cannot tell us why.

So, here comes [**Vectorless RAG**](https://outcomeschool.com/blog/vectorless-rag) to the rescue.

**Vectorless RAG = RAG without the vectors.** Instead of searching by number similarity, we let the LLM itself look at the structure of the document and decide which part to open, exactly the way a human finds an answer in a book.

Suppose we buy a washing machine and want to know about the warranty. We get a 200-page manual. We do not measure the similarity of anything. We open the table of contents, see "Chapter 9: Warranty and Service", jump to page 154, and read it. That is the whole idea.

It works in two phases:

- **Preparing the document:** We build a tree out of the document, which is the same thing as a table of contents. For every node, we store the title, a one or two line summary, and the location of the real text. We do not cut anything.
- **Answering the question:** We show the LLM only the top level of the tree and ask which chapters can hold the answer. We open only those chapters and ask again. We keep going down, level by level (this is called **tree search**), until we reach the right sections. Then we send the full text of those sections to the LLM to write the final answer, along with the section number it used.

Let me tabulate the differences between Vector RAG and Vectorless RAG for your better understanding so that you can decide which one to use based on your use case.

| Vector RAG                                         | Vectorless RAG                                         |
| -------------------------------------------------- | ------------------------------------------------------ |
| Needs an embedding model and a vector database.    | Needs neither.                                         |
| Documents are cut into fixed size chunks.          | Documents are kept whole and read section by section.  |
| Search by measuring distance between numbers.      | Search by the LLM reading titles and summaries.        |
| No reasoning during the search.                    | Reasoning at every step of the search.                 |
| Very fast and very cheap for each question.        | Slower and costlier, because it needs a few LLM calls. |
| Hard to explain why a chunk was picked.            | Easy to explain, because the LLM gives its reason.     |
| Scales very well to millions of documents.         | Works best on long and well structured documents.      |
| Struggles with exact codes, numbers, and negation. | Handles exact codes, numbers, and negation well.       |

We must use **Vector RAG** for a very large number of short documents where speed and low cost matter, like a help center with a million articles. We must use **Vectorless RAG** for long, well structured documents where a wrong answer is expensive, like insurance policies, legal contracts, annual reports, and technical manuals. Many strong systems use both: a cheap vector or keyword search narrows millions of documents down to twenty, and then tree search finds the exact section inside those twenty.

To learn RAG, Vector Databases, embeddings, and retrieval pipelines end to end with hands-on projects, check out the [AI and Machine Learning Program](https://outcomeschool.com/program/ai-and-machine-learning) by Outcome School.
