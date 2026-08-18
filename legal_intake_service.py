"""Stream a legal matter update through an OpenAI-compatible Infrai client."""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator
from datetime import date
from enum import Enum

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI
from pydantic import BaseModel, Field, HttpUrl


class DeliveryStatus(str, Enum):
    PENDING = "pending"
    DELIVERED = "delivered"


class MatterIntake(BaseModel):
    matter_name: str = Field(min_length=1, max_length=120)
    client_summary: str = Field(min_length=1, max_length=4_000)
    signed_document_url: HttpUrl
    delivery_status: DeliveryStatus
    response_deadline: date
    as_of: date


class FollowUpDecision(BaseModel):
    required: bool
    days_remaining: int
    reason: str


def decide_follow_up(matter: MatterIntake) -> FollowUpDecision:
    """Escalate delivered matters when their response window is within three days."""
    days_remaining = (matter.response_deadline - matter.as_of).days
    required = matter.delivery_status == DeliveryStatus.DELIVERED and days_remaining <= 3
    if required:
        reason = "Signed documents were delivered and the response deadline is near."
    elif matter.delivery_status == DeliveryStatus.PENDING:
        reason = "Signed document delivery is still pending."
    else:
        reason = "The response deadline is more than three days away."
    return FollowUpDecision(
        required=required,
        days_remaining=days_remaining,
        reason=reason,
    )


def build_prompt(matter: MatterIntake, decision: FollowUpDecision) -> str:
    return (
        "Draft a concise legal matter intake update for a case-management UI. "
        "State the matter, signed-document delivery status, deadline, and follow-up action. "
        "Do not add facts.\n\n"
        f"Matter: {matter.matter_name}\n"
        f"Client summary: {matter.client_summary}\n"
        f"Signed document: {matter.signed_document_url}\n"
        f"Delivery status: {matter.delivery_status.value}\n"
        f"Response deadline: {matter.response_deadline.isoformat()}\n"
        f"Follow-up required: {decision.required}\n"
        f"Follow-up reason: {decision.reason}"
    )


def get_ai_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=os.environ["INFRAI_API_KEY"],
        base_url="https://api.infrai.cc/v1",
        max_retries=3,
    )


def sse(event: str, payload: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, separators=(',', ':'))}\n\n"


async def stream_matter_update(matter: MatterIntake) -> AsyncIterator[str]:
    decision = decide_follow_up(matter)
    yield sse("matter", decision.model_dump())

    stream = await get_ai_client().chat.completions.create(
        model="auto",
        messages=[{"role": "user", "content": build_prompt(matter, decision)}],
        stream=True,
    )
    async for chunk in stream:
        content = chunk.choices[0].delta.content
        if content:
            yield sse("text", {"delta": content})
    yield sse("done", {"matter_name": matter.matter_name})


app = FastAPI(title="Legal matter stream")


@app.post("/matters/stream", response_class=StreamingResponse)
async def stream_intake(matter: MatterIntake) -> StreamingResponse:
    return StreamingResponse(
        stream_matter_update(matter),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
