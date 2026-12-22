from uuid import uuid4

import pytest

from pdv_receipts.store import ReceiptConflictError, ReceiptStore


def test_same_event_twice_keeps_one_receipt(store: ReceiptStore) -> None:
    event_id = uuid4()

    assert store.save(1, event_id, "primeiro") is True
    assert store.save(1, event_id, "segundo") is False

    receipt = store.find(1)
    assert receipt is not None
    assert receipt.text == "primeiro"
    assert receipt.created_at.tzinfo is not None


def test_other_event_for_the_same_sale_is_refused(store: ReceiptStore) -> None:
    store.save(1, uuid4(), "certo")

    with pytest.raises(ReceiptConflictError):
        store.save(1, uuid4(), "outro")

    receipt = store.find(1)
    assert receipt is not None
    assert receipt.text == "certo"


def test_migrating_again_keeps_the_data(store: ReceiptStore) -> None:
    store.save(1, uuid4(), "recibo")

    store.migrate()

    assert store.find(1) is not None
