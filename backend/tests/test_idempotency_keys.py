from app.core.audit import make_idempotency_key


def test_idempotency_stable():
    a = make_idempotency_key("approve_po", "PO-1")
    b = make_idempotency_key("approve_po", "PO-1")
    c = make_idempotency_key("approve_po", "PO-2")
    assert a == b
    assert a != c
    assert len(a) == 32


def test_receipt_key_order_independent_enough():
    # same logical lines should hash same when stringified consistently
    k1 = make_idempotency_key("grn", "PO-1", str(sorted([("a", 1), ("b", 2)])))
    k2 = make_idempotency_key("grn", "PO-1", str(sorted([("b", 2), ("a", 1)])))
    assert k1 == k2
