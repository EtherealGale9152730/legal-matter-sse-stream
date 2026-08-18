from datetime import date

from legal_intake_service import DeliveryStatus, MatterIntake, decide_follow_up


def test_delivered_document_near_deadline_requires_follow_up() -> None:
    matter = MatterIntake(
        matter_name="Riverside lease renewal",
        client_summary="The tenant returned the signed renewal for counsel review.",
        signed_document_url="https://documents.example/renewal.pdf?signature=sample",
        delivery_status=DeliveryStatus.DELIVERED,
        response_deadline=date(2026, 8, 18),
        as_of=date(2026, 8, 15),
    )

    decision = decide_follow_up(matter)

    assert decision.required is True
    assert decision.days_remaining == 3
    assert decision.reason == (
        "Signed documents were delivered and the response deadline is near."
    )


def test_pending_delivery_does_not_trigger_deadline_follow_up() -> None:
    matter = MatterIntake(
        matter_name="Riverside lease renewal",
        client_summary="Counsel is waiting for the signed renewal.",
        signed_document_url="https://documents.example/renewal.pdf?signature=sample",
        delivery_status=DeliveryStatus.PENDING,
        response_deadline=date(2026, 8, 16),
        as_of=date(2026, 8, 15),
    )

    decision = decide_follow_up(matter)

    assert decision.required is False
    assert decision.days_remaining == 1
