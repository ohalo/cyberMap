## Async Processing for Long AI Tasks

Some AI tasks are too long to stream. For example:

- Generating a 100-page report
- Transcribing a 2-hour video
- Running an agent that takes 10 minutes to finish

For these, we do not stream. We do async processing.

The flow happens in two stages:

```
Stage 1: Client kicks off the job and gets a job_id back

   Client  ---request--->   Backend   ---enqueue--->  Queue
   Client  <--job_id, "processing"--   Backend


Stage 2: Worker runs the task in the background

   Queue   ---pull--->   Worker   ---run task--->   Database
                                  (saves result)


Stage 3: Client polls for the result (or gets a webhook)

   Client  ---poll job_id--->   Backend   ---read--->   Database
   Client  <---result/status---  Backend
```

Step by step:

**Step 1:** The client sends the request.

**Step 2:** The backend immediately responds with `{ "job_id": "12345", "status": "processing" }`.

**Step 3:** The backend puts the job in a message queue.

**Step 4:** A background worker picks up the job and runs it.

**Step 5:** When done, the worker stores the result in a database.

**Step 6:** The client polls the status using the Job ID, or gets a webhook callback.

This is the same pattern as regular async processing, but the tasks are AI tasks (LLM calls, embeddings, transcription, etc.).
