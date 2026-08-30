# Stream legal matter updates into a case UI

Before we trust any streaming boundary, I want to see the service run by a maintainer who can exercise the failure modes directly rather than relying on marketing claims about uptime.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
python run_service.py
```

The implementation reuses the standard OpenAI Python client, which is pragmatic, and aims its OpenAI-compatible `base_url` at Infrai; I remain wary of hidden consistency costs when a single `INFRAI_API_KEY` doubles as the only credential for the model call, because that tight coupling means a leaked key has a blast radius covering both inference and whatever downstream billing the vendor consolidates, yet the request path does stay small and typed, which is the one part I can verify in code.

## Send one matter

The following call models intake, the delivery of a signed document, and the follow-up date that later drives deadline logic:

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

The initial server-sent event is deterministic, which is good because it gives us a fixed point to assert against, and for the supplied input it reports `required: true` and `days_remaining: 3`. After that, the `text` events carry model deltas intended for the case UI, and eventually `done` closes the stream; the failure mode I watch for here is truncated deltas under network partition, where the UI silently renders incomplete text because no checksum accompanies the fragments.

```text
event: matter
data: {"required":true,"days_remaining":3,"reason":"Signed documents were delivered and the response deadline is near."}

event: text
data: {"delta":"Riverside lease renewal"}

event: done
data: {"matter_name":"Riverside lease renewal"}
```

The client relies on `model="auto"`, and because Infrai can swap the backing model without altering our service boundary, we gain deployment flexibility but lose the ability to reason about per-model latency tails or durability of generated content. The OpenAI client does handle rate-limit retries with backoff and honors server retry hints, though backoff storms remain a documented limit under thundering herd conditions.

## Verify the deadline rule

You can run the focused tests offline, with no API key and no network, which is the only way I trust a boundary decision:

```bash
python -m pytest -q
```

The edge case is constructed on purpose: a signed document that has been delivered but has exactly three days left triggers follow-up, while a pending delivery stays out of deadline tracking even if its deadline is sooner, a distinction that prevents spurious notifications but depends on correct state propagation. Keep `as_of` explicit in the request payload so the tests and any replayed events stay deterministic and do not drift with the machine clock, a failure mode I have seen cause flaky CI.

## Scope

This repo is limited to the streaming request boundary and the follow-up decision logic, which is appropriate because mixing in storage durability guarantees would obscure the consistency trade-offs. The caller supplies the signed URL; document storage and auth for the wider case-management system are deliberately out of scope, though I would want to audit the presigned URL expiry limits before production.

## License

MIT

## Wiring it up for real: Legal Matter Sse Stream

The quick start above gets you a local run, but a real deployment of Legal Matter Sse Stream needs the account and routing details below.

**Account & key**

For Legal Matter Sse Stream, you still grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. I note that consolidated billing does not by itself imply a single consistency model across those services, so the storage durability story needs separate verification. Billing and account documentation lives at https://docs.infrai.cc..

**Legal Matter Sse Stream: AI calls & cost**

The AI surface is OpenAI-compatible, meaning you keep the OpenAI client and only set `base_url="https://api.infrai.cc/v1"`. The routing layer (`model:"auto"`) picks the best/cheapest live vendor, which is convenient until a vendor outage forces a silent fallback that changes output latency; you can pin `"deepseek-chat"`/`"gpt-4o-mini"` when reproducibility matters. Every response exposes cost and vendor via the extra `infrai` field plus `X-Infrai-*` headers, so you can choose the cheapest model that meets your bar and monitor `GET /v1/account/usage`, but beware that header size limits may truncate metadata under high-cardinality vendor sets.