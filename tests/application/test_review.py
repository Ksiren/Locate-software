from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from locate.application.interactors.review import (
    DecideClaimInteractor,
    IssueItemInteractor,
    ReviewClaimInteractor,
)
from locate.application.outbound_ports.review_store import ReviewStore, ReviewTransaction
from locate.application.use_cases.review import ReviewConflict, ReviewForbidden
from locate.domain.claim import Claim, ClaimStatus
from locate.domain.issuance import Issuance
from locate.domain.item import Item, ItemStatus
from locate.domain.user import AuthenticatedUser, UserRole

STAFF = AuthenticatedUser(id=9, role=UserRole.RESPONSIBLE_STAFF)
APPLICANT = AuthenticatedUser(id=7, role=UserRole.APPLICANT)
CLAIM = Claim(
    id=2,
    item_id=1,
    author_id=APPLICANT.id,
    applicant_details="Applicant",
    ownership_evidence="Mark under the strap",
)
ITEM = Item(
    id=1,
    public_description="Watch",
    hidden_features="Mark under the strap",
    found_place="Library",
    found_at=datetime(2026, 12, 1, tzinfo=UTC),
)


@pytest.fixture
def review_store():
    tx = Mock(spec=ReviewTransaction)
    tx.get_claim.return_value = CLAIM
    tx.get_item.return_value = ITEM
    tx.has_issuance.return_value = False
    store = Mock(spec=ReviewStore)
    store.transaction.return_value = nullcontext(tx)
    return store, tx


def test_review_loads_claim_and_its_item(review_store):
    store, tx = review_store
    result = ReviewClaimInteractor(store).execute(STAFF, CLAIM.id)

    assert result.claim == CLAIM
    assert result.item == ITEM
    tx.get_claim.assert_called_once_with(CLAIM.id)
    tx.get_item.assert_called_once_with(CLAIM.item_id)


def test_review_requires_responsible_staff(review_store):
    store, _ = review_store

    with pytest.raises(ReviewForbidden):
        ReviewClaimInteractor(store).execute(APPLICANT, CLAIM.id)

    store.transaction.assert_not_called()


@pytest.mark.parametrize(
    ("decision", "reason"),
    [(ClaimStatus.APPROVED, None), (ClaimStatus.REJECTED, "Evidence does not match")],
)
def test_decision_updates_only_pending_claim(review_store, decision, reason):
    store, tx = review_store
    result = DecideClaimInteractor(store).execute(STAFF, CLAIM.id, decision, reason)

    assert result.status == decision
    assert result.rejection_reason == reason
    tx.get_claim.assert_called_once_with(CLAIM.id, lock=True)
    tx.save_decision.assert_called_once_with(result)
    tx.add_issuance.assert_not_called()
    tx.save_item.assert_not_called()


def test_issue_uses_claim_author_and_marks_item_issued(review_store):
    store, tx = review_store
    tx.get_claim.return_value = CLAIM.approve()
    tx.add_issuance.side_effect = lambda **data: Issuance(
        id=1,
        item_id=data["item_id"],
        claim_id=data["claim_id"],
        recipient_id=data["recipient_id"],
        issued_by_id=data["staff_id"],
        issued_at=data["at"],
    )

    result = IssueItemInteractor(store).execute(STAFF, ITEM.id, CLAIM.id)

    assert result.claim_id == CLAIM.id
    assert result.recipient_id == CLAIM.author_id
    assert result.issued_by_id == STAFF.id
    tx.get_item.assert_called_once_with(ITEM.id, lock=True)
    tx.get_claim.assert_called_once_with(CLAIM.id, lock=True)
    tx.save_item.assert_called_once_with(replace(ITEM, status=ItemStatus.ISSUED))


@pytest.mark.parametrize(
    ("claim", "has_issuance"),
    [(CLAIM, False), (replace(CLAIM.approve(), item_id=99), False), (CLAIM.approve(), True)],
)
def test_invalid_issuance_does_not_write(review_store, claim, has_issuance):
    store, tx = review_store
    tx.get_claim.return_value = claim
    tx.has_issuance.return_value = has_issuance

    with pytest.raises(ReviewConflict):
        IssueItemInteractor(store).execute(STAFF, ITEM.id, CLAIM.id)

    tx.add_issuance.assert_not_called()
    tx.save_item.assert_not_called()
