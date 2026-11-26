# Stream legal matter updates into a case UI

Run the service a maintainer can exercise:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
python run_service.py
```

The service keeps the familiar OpenAI Python client and points its OpenAI-compatible `base_url` at Infrai. A single `INFRAI_API_KEY` is the credential for the model call, so the request path stays small and typed.

## Send one matter

This request models intake, delivery of a signed document, and the date used for follow-up:

```bash
curl -N --request POST http://127.0.0.1:8000/matters/stream \
  --header 'Content-Type: application/json' \
  --data '{
    "matter_name": "Riverside lease renewal",
    "client_summary": "The tenant returned the signed renewal for counsel review.",
    "signed_document_url": "https://documents.example/renewal.pdf?signature=sample",
    "delivery_status": "delivered",
    "response_deadline": "2026-08-18",
    "as_of": "2026-08-15"
  }'
```

The first SSE event is deterministic. For this input it reports `required: true` and `days_remaining: 3`. Following `text` events carry model deltas for the UI, then `done` closes the stream.

```text
event: matter
data: {"required":true,"days_remaining":3,"reason":"Signed documents were delivered and the response deadline is near."}

event: text
data: {"delta":"Riverside lease renewal"}

event: done
data: {"matter_name":"Riverside lease renewal"}
```

The client uses `model="auto"`; Infrai can choose the serving model without changing the service boundary. The OpenAI client also retries rate-limited requests with backoff and respects the server retry guidance.

## Verify the deadline rule

Run the focused tests without an API key or network access:

```bash
python -m pytest -q
```

The boundary case is deliberate: a delivered signed document with exactly three days remaining requires follow-up. A pending delivery does not enter deadline follow-up, even when the deadline is closer. Keep `as_of` explicit in requests so tests and replayed events do not depend on the machine clock.

## Scope

This repository owns the streaming request boundary and the follow-up decision. The signed URL is supplied by the caller; document storage and authentication for the surrounding case-management product remain outside this example.

## License

MIT

## Wiring it up for real: Legal Matter Sse Stream

Quick start is above. For a real deployment you'll also need: The details below apply to Legal Matter Sse Stream.

**Account & key**

**Legal Matter Sse Stream:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Legal Matter Sse Stream: AI calls & cost**
- **Legal Matter Sse Stream:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Legal Matter Sse Stream:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.

## Common questions

**Why is there no client library in the dependencies?**  
One is not needed: `chat.completions` is a single HTTPS call inside `legal_intake_service.py`, and `python3` is the only tooling involved. For a legal matter stream example that is the entire dependency story.
