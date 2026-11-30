## 向量数据库

传统数据库按行和列存储数据，擅长精确匹配查询。

但在 AI 中，我们要处理的是嵌入。**[嵌入](https://outcomeschool.com/blog/what-are-embeddings)**是一长串数字（根据模型不同，通常是 768、1024、1536 或 3072 个数字），它以一种捕捉语义的方式来表示一段文本。两段意思相近的文本，其对应的数字会靠得很近。这让我们能够做[**语义搜索**](https://outcomeschool.com/blog/how-does-semantic-search-work)，也就是按含义而不是按确切的词来搜索。图像也可以转成嵌入，我们有一篇详细的博客文章讲[图像嵌入是如何工作的](https://outcomeschool.com/blog/how-do-image-embeddings-work)。

当要查找相似的文本片段时，我们不能用 SQL 的 `WHERE`。我们必须用数学公式来计算两个嵌入之间的相似度，比如[**余弦相似度**](https://outcomeschool.com/blog/cosine-similarity)（衡量两个向量指向同一方向的接近程度）或**点积**（把两个向量中的数字相乘再求和）。两者都会给出一个可排序的相似度分数。

普通数据库做这件事太慢了。所以我们使用[**向量数据库**](https://outcomeschool.com/blog/how-does-a-vector-database-work)。

向量数据库是专门为以下用途构建的：

- 存储嵌入
- 极快地搜索与给定查询最相似的嵌入

向量数据库的例子有：Pinecone、Weaviate、Qdrant、Chroma。一些传统数据库也支持向量：带 pgvector 的 PostgreSQL、MongoDB 和 Redis。

在内部，向量数据库使用称为**向量索引**的特殊算法，即使有数百万甚至数十亿个向量，也能快速进行相似度搜索。

把查询与存储的每一个向量逐一比较虽然准确，但在大规模下太慢了。因此，向量索引使用[**近似最近邻（ANN）搜索**](https://outcomeschool.com/blog/how-does-approximate-nearest-neighbor-ann-search-work)。ANN 牺牲一点点准确率，换来数千倍的速度提升。它无需检查全部向量，就能找到几乎可以肯定是最接近的那些向量。

<a id="vector-index-types"></a>
### 向量索引类型

接下来，我们来了解不同类型的向量索引。有四种索引会反复出现，每一种都有基于数据集大小和内存预算的最佳适用场景。

- **HNSW（Hierarchical Navigable Small World，分层可导航小世界）：**构建一个图，并用贪心方式遍历它来找到最近邻。快速、准确、易用，是大多数团队的首选。当索引能放进内存时（通常最多约 1 亿个向量）表现非常好。
- **IVF（Inverted File Index，倒排文件索引）：**把向量聚类，只搜索最相关的簇。适合内存紧张的情况。常与 **PQ（Product Quantization，乘积量化）**结合来压缩向量。我们用一点点召回率损失换取大量内存节省。
- **DiskANN：**为索引放不进内存的场景而设计。它以最小化随机读取的方式把图存储在磁盘上，适合单机配 SSD 的大数据集。
- **ScaNN（来自 Google）：**用于十亿级向量规模。它把量化（压缩向量以减少内存占用）与一种智能的聚类技巧结合起来，聚焦于对相似度最重要的方向，从而在超大规模下实现高召回率。

经验法则：

- 最多约 1 亿个向量且索引能放进内存：用 **HNSW**。
- 内存成本占主导，且我们能接受小幅召回率下降：用 **IVF + PQ**。
- 索引放不进内存但有 SSD：用 **DiskANN**。
- 十亿级向量：用 **ScaNN**。

对大多数应用来说，PostgreSQL 里的 pgvector 配合 HNSW 就足够了。我们并不总是需要专门的向量数据库。

<a id="rag-retrieval-augmented-generation"></a>
