## Streaming Responses

In regular APIs, the server sends one response after the work is done.

In AI, we cannot wait for the full response. A long answer can take 30 seconds. The user cannot stare at a blank screen for 30 seconds.

So we **stream** the response. As soon as the LLM generates a token, we send it to the user. The user sees the text appear word by word. This is called [**Token Streaming**](https://outcomeschool.com/blog/how-does-token-streaming-work).

The difference between a regular response and a streamed response looks like below:

```
Regular HTTP (no streaming)

   Client                       Server
     |                            |
     | --- request -------------> |
     |                            |  (model generates 500 tokens)
     |                            |  ...
     |                            |  ~10 seconds later
     | <-- full response -------- |
     |     (all 500 tokens)       |


Streaming (SSE)

   Client                       Server
     |                            |
     | --- request -------------> |
     | <-- "Once" --------------- |  ~800 ms (TTFT)
     | <-- " upon" -------------- |
     | <-- " a" ----------------- |
     | <-- " time" -------------- |
     |        ...                 |
     | <-- " end" --------------- |  ~10 seconds total
     | <-- [DONE] --------------- |
     |                            |
```

In streaming, the user sees the first token at TTFT (under a second) and watches the response build up. In a regular HTTP response, the user stares at a blank screen for 10 seconds and then everything appears at once. Streaming is what makes a slow LLM feel fast. It works perfectly.

There are two main ways to stream. We have a separate detailed blog on [HTTP Request, Long Polling, WebSocket, and SSE](https://outcomeschool.com/blog/http-request-long-polling-websocket-sse) that explains these in depth.

### Server-Sent Events (SSE)

The most popular way. The client opens an HTTP connection. The server keeps it open and writes chunks as they come. Each chunk is a small message that starts with `data:`, and the stream ends with a special `[DONE]` marker. This is what ChatGPT uses on the web.

### WebSockets

A two-way streaming connection. Used when we also need to receive messages from the client mid-stream (like cancel a request or send more context).

Streaming changes a lot of things in our backend:

- The connection has to stay alive for a long time (sometimes minutes).
- We cannot use a normal load balancer that times out at 30 seconds. We need to configure long timeouts.
- We need to handle disconnections gracefully (the user closes the tab).
