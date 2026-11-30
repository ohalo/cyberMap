## Message Queues in AI Systems

Message queues are heavily used in AI for the same reasons as regular systems: decoupling, reliability, and retry.

But in AI, the messages are heavier (long prompts, large documents, audio files). And the workers are slower (LLM calls, transcription).

Common usage:

- **Document indexing pipeline:** When a user uploads a PDF, we put it in a queue. A worker pulls it, chunks it, embeds it, and stores it in the Vector DB. This can take minutes.
- **Long agent runs:** An agent can take 5 minutes. We put the run in a queue and the worker handles it.
- **Bulk inference:** We have 10000 customer reviews to summarize. We put them all in a queue and have many workers process them in parallel.

Tools used: AWS SQS, RabbitMQ, Apache Kafka, Redis Streams.

Kafka shines when many independent consumers need to read the same stream of messages (for example, an indexing worker and an analytics worker both reading every uploaded document). SQS and RabbitMQ shine when each message should be processed by exactly one worker (a classic job queue). We pick based on the consumption pattern, not the AI part.
