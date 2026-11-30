## Rate Limiting in AI

In regular APIs, we rate-limit by requests per second. Like 100 requests per minute per user.

In AI, this is not enough. Two requests can be very different in cost. One request can be 100 tokens, another can be 100,000 tokens.

So in AI, we rate-limit on multiple dimensions.

### Tokens Per Minute (TPM)

We track how many tokens a user has used in the last minute and block them after a limit.

### Requests Per Minute (RPM)

Same as before, but in addition to TPM.

### Concurrent Requests

How many requests is a user running at the same time? This matters because LLM requests are long-running.

### Cost-Based Rate Limiting

In some apps, we directly track the dollar cost a user is consuming and apply a cost cap.

Tools like Kong, Tyk, and Portkey provide multi-dimensional rate limiting for AI workloads.

Here, we have rate-limited on tokens, requests, concurrency, and cost together. This is critical because a buggy client can otherwise burn through our entire budget in minutes. Now, our AI system can stay safe under sudden load and abusive traffic.
