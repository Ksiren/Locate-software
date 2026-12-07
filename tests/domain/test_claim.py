from dataclasses import replace

import pytest

from locate.domain.claim import Claim, ClaimStatus
from locate.domain.item import Item, ItemStatus

_REJECTION_REASON = "Описание не совпадает с находкой"


@pytest.fixture
def pending_claim(item_on_hold: Item) -> Claim:
    return Claim(
        id=1,
        item_id=item_on_hold.id,
        author_id=20,
        applicant_details="Контакт заявителя",
        ownership_evidence="Гравировка на крышке",
    )


def test_two_claims_can_be_approved_while_the_item_stays_on_hold(
    pending_claim: Claim, item_on_hold: Item
) -> None:
    other_claim = replace(pending_claim, id=2, author_id=21)

    assert pending_claim.status == ClaimStatus.PENDING
    for claim in (pending_claim, other_claim):
        assert claim.approve() == replace(claim, status=ClaimStatus.APPROVED)
    assert item_on_hold.status == ItemStatus.ON_HOLD


def test_rejection_records_the_reason(pending_claim: Claim) -> None:
    rejected = pending_claim.reject(_REJECTION_REASON)

    assert rejected.status == ClaimStatus.REJECTED
    assert rejected.rejection_reason == _REJECTION_REASON


@pytest.mark.parametrize("reason", ["", "   "])
def test_rejection_requires_a_nonblank_reason(pending_claim: Claim, reason: str) -> None:
    with pytest.raises(ValueError):
        pending_claim.reject(reason)
    assert pending_claim.status == ClaimStatus.PENDING


@pytest.mark.parametrize("status", [ClaimStatus.PENDING, ClaimStatus.APPROVED])
def test_only_a_rejected_claim_can_have_a_rejection_reason(
    pending_claim: Claim, status: ClaimStatus
) -> None:
    with pytest.raises(ValueError):
        replace(pending_claim, status=status, rejection_reason=_REJECTION_REASON)


def test_a_rejected_claim_cannot_be_loaded_without_a_reason(pending_claim: Claim) -> None:
    with pytest.raises(ValueError):
        replace(pending_claim, status=ClaimStatus.REJECTED)


def test_decided_claims_cannot_be_approved_or_rejected_again(pending_claim: Claim) -> None:
    for claim in (pending_claim.approve(), pending_claim.reject(_REJECTION_REASON)):
        with pytest.raises(ValueError):
            claim.approve()
        with pytest.raises(ValueError):
            claim.reject(_REJECTION_REASON)
