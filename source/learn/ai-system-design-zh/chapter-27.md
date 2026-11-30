## AI 中的限流

在普通 API 中，我们按每秒请求数限流。比如每个用户每分钟 100 个请求。

在 AI 中，这还不够。两个请求的成本可能天差地别。一个请求可能只有 100 个 Token，另一个可能有 100,000 个 Token。

所以在 AI 中，我们在多个维度上限流。

<a id="tokens-per-minute-tpm"></a>
### 每分钟 Token 数（TPM）

我们跟踪某个用户在最后一分钟里用了多少 Token，并在超过限制后阻断他们。

<a id="requests-per-minute-rpm"></a>
### 每分钟请求数（RPM）

和之前一样，但作为 TPM 的补充。

<a id="concurrent-requests"></a>
### 并发请求

某个用户同时在跑多少个请求？这很重要，因为 LLM 请求是长时间运行的。

<a id="cost-based-rate-limiting"></a>
### 基于成本的限流

在某些应用中，我们直接跟踪用户消耗的美元成本，并施加成本上限。

Kong、Tyk 和 Portkey 这类工具为 AI 负载提供多维度的限流。

这里，我们把 Token、请求、并发和成本一起纳入限流。这一点至关重要，否则一个有 bug 的客户端可能在几分钟内烧光我们整个预算。现在，我们的 AI 系统能够在突发负载和滥用流量下保持安全。

<a id="ai-gateway"></a>
