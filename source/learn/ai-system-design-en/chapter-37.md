## Multimodal Systems

So far, we have talked about text-only models. But modern AI systems work with images, audio, and video too. These are called [**multimodal**](https://outcomeschool.com/blog/multimodal-ai) systems. In simple words, a multimodal model can understand, and sometimes generate, more than one kind of data. Inside the model, each kind of data is converted into embeddings in a shared space, so that an image of a cat and the word "cat" land close together.

Examples:

- ChatGPT can look at an image and describe it.
- Whisper can take audio and transcribe it.
- Veo and Sora can take text and generate video.
- GPT-5.5 can take a screenshot of a webpage and write code for it.

In a multimodal system, the system design has a few extra concerns.

### Storage

Images, audio, and video are big. We do not store them in our regular database. We store them in **blob storage** (AWS S3, Cloudflare R2) and keep only the URL or ID in the database.

### Pre-processing Pipeline

Before sending media to the LLM, we usually:

- Resize images (LLMs only need a certain resolution)
- Convert formats (mp3 to wav for audio, mp4 to frames for video)
- Compress to reduce token cost (some image models charge per pixel)

### Token Cost

Images, audio, and video take many more tokens than text. A single high-resolution image can cost 1500 to 3000 tokens. A 1-minute audio clip can cost 1000 tokens. Cost tracking has to take this into account. We have a detailed blog on [How does a Vision-Language Model (VLM) work?](https://outcomeschool.com/blog/vision-language-model-vlm) that explains how an image is turned into tokens that the LLM can read.

### Output Modalities

Some models output text only, but they accept images. Some models can output images, audio, or video. The architecture has to handle the right input and output channels for each model.

### Latency

Generating an image or video is much slower than generating text. A video can take minutes. So multimodal systems heavily use async processing and streaming.

### Voice and Realtime APIs

Now, let's discuss voice AI. This is a special and increasingly important multimodal case. A voice AI app (like ChatGPT Voice, a phone-based support bot, or a meeting assistant) needs three things in real time:

- **STT (Speech-to-Text):** Convert the user's voice into text.
- **LLM:** Reason about the text and produce a response.
- **TTS (Text-to-Speech):** Convert the response back into audio.

In a naive setup, we run STT to completion, then LLM to completion, then TTS to completion. The user hears nothing for several seconds. This feels broken.

In production, we use **bidirectional streaming**: STT streams text out as the user speaks, the LLM starts thinking on partial input, and TTS streams audio out as soon as the first words are ready.

```
                  bidirectional streaming
   User speaks --> STT --> partial text --> LLM --> partial text
                                                       |
                                                       v
   User hears <-- TTS <-- partial audio <----------- response
```

The transport is usually **[WebRTC](https://outcomeschool.com/blog/voice-and-video-call)** (a browser-native protocol designed for real-time audio and video), **WebSocket** (a long-lived two-way connection), or **SIP** (the standard protocol used by phone networks to set up voice calls). Plain HTTP cannot keep up.

To see how these transports differ, we have a detailed blog on [How do WebRTC and WebSocket differ for voice AI agents?](https://outcomeschool.com/blog/webrtc-vs-websocket-for-voice-ai) that explains why a lost packet freezes the audio on a WebSocket, how WebRTC keeps the delay low with UDP, a jitter buffer, and echo cancellation, and when to use which one.

We have a detailed blog on [What are audio frames and chunk sizes in a real-time voice pipeline?](https://outcomeschool.com/blog/audio-frames-and-chunk-sizes) that explains how the audio is cut into small frames, how to calculate their size, and how the chunk size trades delay against overhead.

We also have a detailed blog on [Why do sample rates like 8 kHz, 16 kHz, and 24 kHz matter for voice agents?](https://outcomeschool.com/blog/sample-rates-for-voice-agents) that explains why phone audio arrives at 8 kHz, why speech recognition expects 16 kHz, why voice output often uses 24 kHz, and what goes wrong when these sample rates do not match.

We have a detailed blog on [How does the Opus codec compress voice for real-time calls?](https://outcomeschool.com/blog/opus-codec) that explains how Opus shrinks the voice around 30 times with its SILK and CELT engines, how it saves data during silence, and how it handles lost packets.

We also have a detailed blog on [How does a jitter buffer keep voice audio smooth over a bad network?](https://outcomeschool.com/blog/jitter-buffer) that explains how the jitter buffer holds and reorders the incoming packets, how a fixed jitter buffer differs from an adaptive one, and how late and lost packets are handled.

We have a detailed blog on [How does packet loss concealment hide missing audio?](https://outcomeschool.com/blog/packet-loss-concealment) that explains how the receiver fills a lost packet with a believable sound, how the approaches evolved from playing silence to repeating the pitch of the voice, and how codecs like Opus and neural networks make a better guess.

We also have a detailed blog on [How does a voice AI agent answer a phone call?](https://outcomeschool.com/blog/phone-calls-in-voice-agents) that explains how a call travels from the phone network through a telephony provider to our server, how the caller's voice arrives as a stream of small audio chunks over a WebSocket, how the agent speaks back into the call and handles interruptions, and how the call ends or gets transferred to a human.

We have a detailed blog on [How do SIP and RTP carry a phone call to a voice agent?](https://outcomeschool.com/blog/sip-and-rtp) that explains how SIP rings the voice agent and agrees on the audio format with SDP, how RTP carries the voice in small packets with sequence numbers and timestamps, what the agent does with those packets, and how the call ends.

We also have a detailed blog on [Why does phone audio make speech recognition worse?](https://outcomeschool.com/blog/phone-audio-and-speech-recognition) that explains how a phone call cuts off the high sounds of our voice, how the codec, lost packets, and noise damage the audio further, why a model trained on clean audio struggles with phone audio, and what we can do to make speech recognition work better on phone calls.

We have a detailed blog on [How does DTMF keypad input work in a voice agent?](https://outcomeschool.com/blog/dtmf-in-voice-agents) that explains how every key press becomes two tones, how the tones reach the agent inside the audio or as separate events, how the agent collects the digits and passes them to the LLM, and how sensitive digits like a PIN stay away from the LLM.

We also have a detailed blog on [How does voicemail and answering machine detection work?](https://outcomeschool.com/blog/answering-machine-detection) that explains how an outbound voice agent finds out whether a live person or a voicemail picked up, how timing rules on speech and silence catch many machines, how the beep is found, how an audio model and the transcript make the decision more accurate, and where the detection fails.

We have a detailed blog on [How does an outbound calling voice agent work?](https://outcomeschool.com/blog/outbound-calling-voice-agent) that explains how the agent decides whom to call and when, how the call reaches a phone through a telephony provider, how it tells a human from a voicemail, how it opens and runs the conversation, and how every call ends with a saved outcome and a plan for the next try.

We also have a detailed blog on [How does a voice agent transfer a call to a human with context?](https://outcomeschool.com/blog/call-transfer-with-context) that explains how the agent decides when a human is needed, what context it packages with an LLM-written summary, how a cold transfer differs from a warm transfer, and how the call and the context reach the human together through SIP headers and a context store.

Modern providers expose **Realtime APIs** that bundle all three: OpenAI Realtime API, Amazon Polly Bidirectional Streaming, Deepgram Voice Agent, Inworld, Soniox, x.ai Voice. These collapse STT, LLM, and TTS into a single low-latency pipeline.

Latency targets in voice AI are tight. End-to-end speech-to-speech latency under 800 ms feels conversational. Above 1.5 s feels broken. This is much tighter than text chat.

The most important metric for a voice agent is **Voice-to-Voice Latency**, which is the time between the moment the user stops speaking and the moment the user hears the first sound of the agent's reply. Let's see where every millisecond goes in a cascaded pipeline with a target of 800 ms:

| Stage                               | Target              | Notes                                                  |
| ----------------------------------- | ------------------- | ------------------------------------------------------ |
| Network: user to server (audio in)  | 30 to 80 ms         | Depends on distance. Deploy in regions close to users. |
| Turn detection wait                 | 150 to 300 ms       | Dynamic silence threshold with semantic model.         |
| STT final transcript                | 50 to 150 ms        | Streaming STT has most words ready already.            |
| LLM time to first token             | 150 to 300 ms       | Small fast model, prompt caching, short context.       |
| LLM first sentence complete         | 100 to 200 ms       | Streaming tokens, first sentence is short.             |
| TTS time to first audio byte        | 80 to 200 ms        | Streaming TTS.                                         |
| Network: server to user (audio out) | 30 to 80 ms         | Plus jitter buffer on client.                          |
| **Total**                           | **600 to 1,300 ms** | Target 800 ms at p50, under 1.2 s at p95.              |

Here, we can notice that there is no single stage that we can ignore. A few rules to remember:

- **Stream everything.** Never wait for a full transcript, a full LLM reply, or a full TTS output.
- **Overlap stages.** While TTS speaks sentence one, the LLM writes sentence two.
- **Co-locate.** Keep the orchestrator, STT, LLM, and TTS in the same data center. Every network hop between them adds 10 to 50 ms.
- **Warm connections.** Keep connections to STT and TTS already open before the call starts.
- **Pre-generate the greeting.** The first line is always the same, so we cache its audio and play it instantly.
- **Fillers buy time.** A quick "Sure, let me check" makes a 2-second tool call feel fine.

We have a detailed blog on [How do you build a latency budget for a voice AI agent?](https://outcomeschool.com/blog/voice-agent-latency-budget) that explains how to pick the target, split it across every stage, measure the real numbers at p50 and p95, and cut the biggest delay first.

We have a detailed blog on [How does the voice-to-voice latency of a voice agent get measured?](https://outcomeschool.com/blog/voice-to-voice-latency) that explains how to measure this number correctly with a two-channel recording of the call and track it at p50 and p95 over many calls.

We have a detailed blog on [Why does the time-to-first-audio matter more than total response time?](https://outcomeschool.com/blog/time-to-first-audio) that explains why the user feels only the silence before the first sound, and how streaming hides the rest of the reply inside the listening time.

We have a detailed blog on [How does sentence chunking feed LLM output into TTS faster?](https://outcomeschool.com/blog/sentence-chunking-for-tts) that explains how the agent cuts the streamed tokens into sentences and sends each one to the TTS while the LLM is still writing.

We have a detailed blog on [How does a TTS model start speaking before the full sentence arrives?](https://outcomeschool.com/blog/streaming-tts) that explains how a small lookahead of a few words, and newer models that read text and speak at the same time, let the TTS start speaking early while still sounding natural.

We have a detailed blog on [How does speculative LLM generation start replying before the user finishes?](https://outcomeschool.com/blog/speculative-generation-in-voice-agents) that explains how the agent sends the user's words to the LLM before the end of the turn is confirmed, keeps the reply hidden in a buffer, and plays it only if the final words match, so the LLM time hides inside the silence wait.

We have a detailed blog on [How do filler phrases hide latency in a voice agent?](https://outcomeschool.com/blog/filler-phrases-in-voice-agents) that explains when the agent says a short line like "Let me check that for you" while a tool call runs, the ways to produce it, and how to keep it in the conversation history.

We have a detailed blog on [How does a voice agent hide the delay of a slow tool call?](https://outcomeschool.com/blog/slow-tool-calls-in-voice-agents) that explains how the agent speaks a short line right away, gives progress updates during a long wait, keeps talking while the tool runs in the background, starts read-only tools early, and handles a timeout.

Other voice-specific concerns:

- **Voice activity detection (VAD):** Knowing when the user has stopped speaking so the model can start thinking. We have a detailed blog on [turn-taking in a voice AI agent](https://outcomeschool.com/blog/what-is-turn-taking-in-a-voice-ai-agent) that explains end-of-turn detection, semantic turn detection, and backchannels. We have a detailed blog on [How does endpointing decide when the user has finished speaking?](https://outcomeschool.com/blog/endpointing-in-voice-agents) that explains the silence timer, the word-based and voice-based turn detectors, and how the agent combines them to reply fast without cutting the user off. We have a detailed blog on [How do silence-based and model-based turn detection differ?](https://outcomeschool.com/blog/silence-vs-model-based-turn-detection) that explains why a fixed silence timeout fails, and how a turn detection model reads the words and the sound of the voice to decide when the user is done. We have a detailed blog on [How does dynamic endpointing adapt to how fast a user talks?](https://outcomeschool.com/blog/dynamic-endpointing) that explains how the agent learns the normal pauses of each user and turns them into a waiting time, so a fast talker gets a quick reply and a slow talker is not cut off. We have a detailed blog on [How does a voice agent handle long pauses when the user is thinking?](https://outcomeschool.com/blog/long-pauses-in-voice-agents) that explains how the agent uses the words, the tone of the voice, and a flexible waiting time to wait through a thinking pause, and how it checks in gently when the user stays silent for very long. We have a detailed blog on [How does a voice agent know a phone number or email is not finished yet?](https://outcomeschool.com/blog/unfinished-input-in-voice-agents) that explains how the agent uses the question it just asked, a check of whether the value looks complete, and a turn detection model to keep listening while the user reads out a phone number or email in small groups. We have a detailed blog on [Why does a voice agent cut people off mid-sentence?](https://outcomeschool.com/blog/voice-agents-cutting-users-off) that explains why a silence timer mistakes a mid-sentence pause for the end of a turn, why simply waiting longer makes the agent slow, and how semantic turn detection and barge-in handling fix it.
- **Interruption handling (barge-in):** What happens when the user starts speaking before the agent is done. We must cancel the LLM and TTS streams, tell the client to drop the audio it has buffered but not yet played, and cut the agent's last turn in the history to only the words the user actually heard. Otherwise, in the next turn, the LLM thinks the user heard things they never heard. We have a detailed blog on [barge-in in a voice AI agent](https://outcomeschool.com/blog/what-is-barge-in-in-a-voice-ai-agent) that explains echo cancellation, false barge-ins, and how the agent detects a real interruption. We have a detailed blog on [How does a voice agent tell a real interruption from a cough or background noise?](https://outcomeschool.com/blog/interruption-vs-background-noise) that explains how noise suppression, voice activity detection, a minimum speech time, and a words check stop coughs and background sounds from cutting the agent off. We have a detailed blog on [What are backchannels, and why should "mm-hmm" not stop the agent?](https://outcomeschool.com/blog/backchannels-in-voice-agents) that explains why short sounds like "mm-hmm" and "okay" mean "go on", and how the agent uses the length, the words, the tone, and the timing of a sound to keep talking through them. We have a detailed blog on [How does a voice agent stop speaking instantly when interrupted?](https://outcomeschool.com/blog/stopping-speech-on-interruption) that explains how the agent clears every place where its audio waits, from the device to the server, cancels the TTS and the LLM, ignores late audio with a reply number, and saves only the part of the reply the user actually heard. We have a detailed blog on [Why does TTS audio buffering make interruptions slow?](https://outcomeschool.com/blog/tts-audio-buffering) that explains why audio created faster than real time piles up in buffers, and how pacing keeps only a small amount of audio on the device so the agent can stop quickly. We have a detailed blog on [How does a voice agent truncate its memory to only what the user actually heard?](https://outcomeschool.com/blog/truncating-context-on-interruption) that explains how the agent measures how much audio was played, turns that time into words with word timestamps, and cuts its saved reply to match. We have a detailed blog on [How does a voice agent recover from a false interruption?](https://outcomeschool.com/blog/false-interruption-recovery) that explains how the agent pauses instead of stopping, waits a short time to check whether the user really spoke, and then continues its reply from where it paused. We have a detailed blog on [How does a voice agent handle the user and agent talking at the same time?](https://outcomeschool.com/blog/overlapping-speech-in-voice-agents) that explains how the agent keeps listening while it speaks, removes its own voice with echo cancellation, decides whether the user's sound is an interruption, a backchannel, or noise, and then either keeps speaking or stops and gives the turn to the user.
- **Diarization:** Knowing which speaker said what in a multi-person call.
- **Noise and accent robustness:** STT quality drops fast in noisy environments and with non-standard accents. We have a detailed blog on [How does a voice agent handle accents and noisy environments?](https://outcomeschool.com/blog/accents-and-noise-in-voice-agents) that explains how noise suppression, voice activity detection, an STT model trained on many voices, context, and confirmation work together to keep the transcript right.
- **Language switching:** Many callers speak two or more languages and switch in the middle of a call, so an agent locked to one language writes down nonsense. We have a detailed blog on [How does a voice agent detect and switch the user's language mid-call?](https://outcomeschool.com/blog/language-switching-in-voice-agents) that explains how the agent finds the spoken language from the audio and the text, uses a confidence score to avoid wrong switches, updates the STT, the LLM, and the TTS together, and handles mixed-language speech.
- **Emotion and tone:** Once the voice becomes text, the agent loses how the caller feels, and a cheerful reply to an upset caller makes them feel unheard. We have a detailed blog on [How does a voice agent match its tone and emotion to the user?](https://outcomeschool.com/blog/emotion-matching-in-voice-agents) that explains how the agent detects emotion from the words and the sound of the voice, combines both signals, decides the tone of its reply, picks the right words, and tells the TTS to speak with the right speed, pitch, and warmth.
- **Spoken replies:** The caller hears the reply instead of reading it, so markdown, bullet points, links, and long paragraphs do not work. We have a detailed blog on [How do you write a system prompt for a voice agent, not a chat bot?](https://outcomeschool.com/blog/voice-agent-system-prompt) that explains how the system prompt asks for short, plain replies, numbers written the way we speak them, one question at a time, care for mishearing, and a short line while a tool runs.
- **Tool calls on a call:** The agent often has to look up an order or book a slot while the caller is on the line. We have a detailed blog on [How does function calling work in a voice AI agent?](https://outcomeschool.com/blog/function-calling-in-voice-agents) that explains how the LLM picks a function and its inputs from what the caller said, how our code runs it and sends the result back, and what changes when the input is a voice, like misheard values, confirmation before risky actions, and silence while the function runs.
- **Structured inputs:** Dates, phone numbers, order IDs, and addresses must come out exactly right, but the caller speaks them freely over a noisy line. We have a detailed blog on [How does a voice agent handle structured inputs like dates, numbers, and addresses?](https://outcomeschool.com/blog/structured-inputs-in-voice-agents) that explains how the spoken words are turned into written values, how the LLM fills each field, how our code checks the value, how the agent confirms it with the caller and speaks it back clearly, and the tricks for dates, long numbers, spellings, and addresses.
- **How the agent speaks:** Plain text makes the TTS engine guess how to read dates, numbers, IDs, and names, and where to pause. We have a detailed blog on [How does SSML control how a voice agent speaks?](https://outcomeschool.com/blog/speech-synthesis-markup-language-ssml) that explains how SSML tags control pauses, speed, stress, and pronunciation, whether our code or the LLM writes the tags, and how to keep tags whole while the reply streams.
- **Names and brands:** A TTS model guesses how to say a rare name or a new brand from its spelling, and the guess is often wrong. We have a detailed blog on [How do pronunciation dictionaries fix how TTS says names and brands?](https://outcomeschool.com/blog/pronunciation-dictionaries-for-tts) that explains how alias and phoneme rules give the TTS the exact way to say each word, how the dictionary is applied right before the TTS step, and where it works well and where it fails.
- **Domain words:** An STT model often mishears rare words like product names, medicine names, and people's names, because they rarely appear in the speech it learned from. We have a detailed blog on [How does keyword boosting help ASR recognize domain words?](https://outcomeschool.com/blog/keyword-boosting-in-asr) that explains how a small list of keywords gives these words a bonus score during decoding, how the bonus is added token by token, how to pick the right boost strength, and where it works well and where it fails.
- **Misheard information:** The STT model can hear "fifty" instead of "fifteen" or "N" instead of "M", and the LLM cannot know that the text is wrong. We have a detailed blog on [How does a voice agent confirm and correct misheard information?](https://outcomeschool.com/blog/confirm-and-correct-in-voice-agents) that explains how the agent uses a confidence score to decide when to confirm, when to use explicit or implicit confirmation, how it reads numbers and spellings back clearly, and how it fixes only the wrong part when the caller says "no".
- **Long calls:** A call can go on for 30 minutes, and sending the full history to the LLM on every turn makes each reply slower and costlier, and important facts get buried. We have a detailed blog on [How does a voice agent manage conversation state across a long call?](https://outcomeschool.com/blog/conversation-state-in-voice-agents) that explains how the agent keeps the recent turns word by word, summarizes the older turns in the background, keeps exact facts in a structured state, tracks the stage of the call, and saves the state so a dropped call can continue.
- **Many specialized agents on one call:** One big agent with long instructions and many tools gets confused and slow, so a big voice system splits the work across specialized agents, like a Greeter, an Orders agent, and a Billing agent. We have a detailed blog on [How do multi-agent handoffs work in a voice AI system?](https://outcomeschool.com/blog/multi-agent-handoffs-in-voice-ai) that explains how a handoff is described to the LLM as a tool, how our code swaps the active agent on the same call, how the context travels with the call, how to keep the switch smooth for the caller, and how to stop handoff loops.
- **Ending the call:** A phone call must be ended on purpose. If the agent hangs up too early, the caller has to call again, and if it never hangs up, it keeps paying to talk to nobody. We have a detailed blog on [How does a voice agent decide when to end the call?](https://outcomeschool.com/blog/call-ending-in-voice-agents) that explains how the agent reacts when the caller hangs up, how the LLM recommends an `end_call` tool once the conversation is complete, how the agent waits for its goodbye to finish playing before closing the line, how silence and time limits end a call, and how our code stops the agent from hanging up too early.
- **Evaluation:** A voice agent can fail even when every sentence the LLM writes is perfect, because the STT can mishear a word, the TTS can say a name wrongly, or the reply can arrive too late. We have a detailed blog on [How do you evaluate a voice AI agent?](https://outcomeschool.com/blog/voice-agent-evaluation) that explains the five checks we run on every call (hearing, doing, speaking, speed, and turn-taking), how we test with simulated callers before launch, and how we keep evaluating real calls after launch.
- **Testing before launch:** Calling the agent by hand after every prompt or model change cannot cover every kind of caller, accent, and noise level. We have a detailed blog on [How do simulated callers test a voice agent automatically?](https://outcomeschool.com/blog/simulated-caller-testing) that explains how an AI caller with a persona and a goal calls our agent, how each test call is graded with rule-based checks and LLM-as-a-judge, how we make the callers sound like real people, and how the same test suite runs after every change to catch regressions.
- **Production metrics:** A voice agent can look good on one number and still fail the caller, for example a high containment rate that hides callers who hung up in frustration. We have a detailed blog on [What metrics matter for a production voice agent?](https://outcomeschool.com/blog/voice-agent-metrics) that explains the latency percentiles, word error rate, turn-taking, answer quality, voice quality, business outcome, reliability, and cost metrics we track, and how we collect them from every call.
- **Debugging a bad call:** When a user complains, the complaint tells us only the symptom, and many steps (STT, turn detection, LLM, tool, TTS) can give the same symptom. We have a detailed blog on [How do you debug a bad voice agent call with traces and recordings?](https://outcomeschool.com/blog/debugging-voice-agent-calls) that explains how a two-channel recording shows what the user heard, how a trace of spans shows what happened inside the agent at each step, how to line up both on the same timeline, how to find the first step where a correct input became a wrong output, and how to turn the bad call into a test.
- **Safety on a live call:** Anyone can call a public phone number, and once the agent speaks a sentence, the caller has already heard it, so a bad reply or a wrong action cannot be taken back. We have a detailed blog on [How do guardrails keep a voice agent safe on live calls?](https://outcomeschool.com/blog/voice-agent-guardrails) that explains how input guardrails catch prompt injection and mask card numbers, how output guardrails check the streamed reply sentence by sentence before TTS, how action guardrails check every tool call and ask for verification and spoken confirmation, and how rule-based checks, small classifiers, and an LLM judge keep all of this fast.

There are two big ways to build a voice agent: the **cascaded pipeline** (STT -> LLM -> TTS) and a single **speech-to-speech** model that takes audio in and gives audio out. Let me tabulate the key differences for your better understanding.

| Aspect                         | Cascaded Pipeline (STT -> LLM -> TTS) | Speech-to-Speech Model                |
| ------------------------------ | ------------------------------------- | ------------------------------------- |
| Voice-to-voice latency         | 700 ms to 1.2 s (heavily optimized)   | 300 ms to 600 ms                      |
| Emotion and tone understanding | Lost when converting to text          | Preserved                             |
| Control over what is said      | Full, text can be checked first       | Limited                               |
| Guardrails and redaction       | Easy                                  | Hard                                  |
| Tool calling                   | Mature and reliable                   | Supported, but less mature            |
| Debugging and evaluation       | Easy, transcript at every stage       | Hard, audio in and audio out          |
| Cost per minute                | Lower                                 | Higher                                |
| Best for                       | Support, banking, healthcare          | Companions, tutors, casual assistants |

We use the **cascaded pipeline** when we need control, compliance, tools, and low cost. This is the default for most business use cases. We use **speech-to-speech** when the natural feel of the conversation is the product itself.

We have a detailed blog on [Cascaded vs Speech-to-Speech: How to choose the right voice agent architecture?](https://outcomeschool.com/blog/cascaded-vs-speech-to-speech) that also explains the half-cascade middle path and how to pick the right one for our use case.

We have a detailed blog on [How do half-duplex and full-duplex voice agents differ?](https://outcomeschool.com/blog/half-duplex-vs-full-duplex-voice-agents) that explains how a full-duplex model listens and speaks at the same time, and how it compares with a turn-by-turn agent that uses barge-in.

We have a complete end-to-end design, with estimation, architecture, turn detection, telephony, scaling, and edge cases, in our detailed blog on [how to Design a Real-Time Voice AI Agent](https://outcomeschool.com/blog/design-a-real-time-voice-ai-agent).

Voice AI is showing up in more and more products in 2026, from phone bots to live meeting assistants, so the design patterns above are worth knowing.

### Edge AI and On-Device Inference

Now, let's flip the picture. So far we have assumed the model runs in the cloud. But more and more apps run small models directly on the device - a phone, a laptop, a watch, a car. This is **Edge AI**.

Examples: Apple Intelligence runs a small foundation model on-device for many features. Gemini Nano runs on Pixel phones. Llama 3.2 1B and 3B were specifically designed for edge.

Why run on the device:

- **Privacy:** The data never leaves the device.
- **Latency:** No round trip to a server.
- **Cost:** No GPU bill.
- **Offline:** Works without internet.

The catch:

- Edge devices have very little memory and compute. We use [Small Language Models (SLMs)](https://outcomeschool.com/blog/small-language-models-slms) of 1B to 8B parameters, heavily [quantized](https://outcomeschool.com/blog/how-does-model-quantization-work) to 4-bit or even 2-bit, and often trained with [Knowledge Distillation](https://outcomeschool.com/blog/how-does-knowledge-distillation-work) from a bigger model.
- Battery life is a real constraint.
- Updates have to be pushed through app updates instead of model rollouts on a server.

A common pattern is **hybrid AI**: the small on-device model handles easy and private requests, and falls back to a cloud model for hard or non-private requests. This is exactly how Apple Intelligence is designed.

```
        [ User's question ]
                |
                v
     [ Small model on the device ]
                |
        Can I handle this?
                |
        +-------+-------+
        |               |
       Yes              No
        |               |
        v               v
   [ Answer on     [ Send to the big
     the device ]    cloud model ]
```

Here, we can see that most questions get answered right on the device, quickly and privately. Only the difficult ones travel to the cloud. A voice assistant works exactly like this: "set a timer for ten minutes" never touches the internet, but "write me a poem about the monsoon" goes to the cloud. And when the network is gone, the device can still handle the simple things instead of failing completely. We have a detailed blog on [Cloud vs On-device Model Deployment](https://outcomeschool.com/blog/cloud-vs-on-device-model-deployment) that compares both in depth.

The device can also help train the model without giving away its data. With federated learning, each device trains the shared model on its own data and sends back only the learned update, never the raw data. We have a detailed blog on [How does Federated Learning train without raw data?](https://outcomeschool.com/blog/federated-learning) that explains this step by step.

When designing an AI system, ask: which parts of the workload can run on the device?
