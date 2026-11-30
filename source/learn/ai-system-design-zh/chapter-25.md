## 长 AI 任务的异步处理

有些 AI 任务长到无法用流式处理。例如：

- 生成一份 100 页的报告
- 转录一段 2 小时的视频
- 运行一个需要 10 分钟才能完成的智能体

对于这些任务，我们不做流式处理，而是做异步处理。

流程分两个阶段发生：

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

逐步来看：

**第 1 步：** 客户端发送请求。

**第 2 步：** 后端立即返回 `{ "job_id": "12345", "status": "processing" }`。

**第 3 步：** 后端把任务放入消息队列。

**第 4 步：** 一个后台 Worker 取出任务并运行它。

**第 5 步：** 完成后，Worker 把结果存入数据库。

**第 6 步：** 客户端用 Job ID 轮询状态，或者收到 webhook 回调。

这和普通的异步处理是同一种模式，只不过任务是 AI 任务（LLM 调用、嵌入、转录等）。

<a id="message-queues-in-ai-systems"></a>
