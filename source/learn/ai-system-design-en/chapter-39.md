## Data Privacy and Compliance

Now, let's talk about a topic that is often skipped in AI System Design but is non-negotiable in production. AI systems handle a lot of sensitive data: user names, emails, medical records, financial details, internal company documents. Without strong privacy controls, we face two big risks:

1. **Regulatory fines.** GDPR has produced billions of euros in cumulative fines since 2018, with the running total tracked publicly on the GDPR Enforcement Tracker. HIPAA violations can run into millions per incident. The EU AI Act adds another layer for high-risk systems.
2. **Reputation damage.** A single PII leak can end customer trust overnight.

So privacy and compliance are not optional. They are part of the system design.

### PII Redaction

The first line of defense is to never let sensitive data reach the LLM in the first place. Before any user input goes to the model, we run it through a **PII redaction** layer:

- **Detect** PII (names, emails, phones, addresses, credit cards, IDs) using regex patterns plus a small **NER (Named Entity Recognition)** model that finds things like person names and locations in free text.
- **Redact or tokenize** the matches. We can replace `john@example.com` with `<EMAIL_1>`. The LLM sees the placeholder and can still reason about it.
- **Restore** the real values in the response (if needed) before showing it to the user.

The same redaction runs on the LLM output. If the model leaks any PII (sometimes from its training data), we catch it on the way out.

Tools: Microsoft Presidio, Gravitee PII Filtering, Tonic.ai, Private AI.

### Data Residency

Many regulations (GDPR, India's **DPDP (Digital Personal Data Protection Act)**, etc.) require that user data stays in a specific region. We have to:

- Pick model providers that offer the right region (OpenAI, Anthropic, AWS Bedrock, Azure all offer EU and US residency).
- Make sure logs, vector DBs, blob storage, and caches all stay in the same region as the user.
- Have a clear data flow diagram for every customer who asks.

### No-Train and BAA Clauses

Two contractual checkboxes that matter:

- **No-train clause:** The model provider must not train future models on our prompts and responses. All major providers offer this on enterprise plans.
- **BAA (Business Associate Agreement):** Required for HIPAA workloads. Without a BAA, we cannot legally send **PHI (Protected Health Information)** to the provider.

### Voice and Multimodal Privacy

Voice data is especially leaky. A single voice call can leave traces in transcripts, audio recordings, debug logs, traces, analytics, and the LLM context window. A spoken credit card number can end up in nine different systems if we are not careful. Voice systems need redaction at every stage of the pipeline, not just at the LLM call.

### Audit Logs

We log every LLM request along with the user, the redacted prompt, the redacted response, and the policy decisions. These logs are the evidence we need when a regulator asks "show me what happened on this date for this user". Logs are retained per the regulation that applies (often 6 months to 7 years).

In short: **privacy and compliance are a layer of the system, not a checklist.** They touch every other layer (gateway, guardrails, observability, storage), and they have to be designed in from day one.
