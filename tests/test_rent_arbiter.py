"""
Test suite cho RentArbiter.

Chạy với genlayer-test (gltest) trên localnet/Studio:
    gltest tests/test_rent_arbiter.py

Bộ test phủ:
  - Happy path: mở lease → bằng chứng → dispute → phán quyết → rút tiền.
  - Edge: deposit = 0 bị từ chối.
  - Edge: deduction vượt deposit bị từ chối.
  - Edge: người ngoài không được mở dispute / rút tiền.
  - Edge: dispute khi chưa có bằng chứng move-out bị từ chối.
  - Bất biến: tổng giải ngân luôn = deposit.

Lưu ý: phần adjudicate() phụ thuộc LLM + web.render nên test tích hợp đầy đủ
cần chạy trên môi trường có inference. Các test dưới tập trung vào logic
deterministic (state machine, quyền, bất biến số học) — phần có thể assert chắc
chắn. Test cho adjudicate dùng kịch bản và kiểm bất biến đầu ra.
"""

import json
import pytest
from gltest import get_contract_factory, create_account
from gltest.assertions import tx_execution_succeeded, tx_execution_failed


DEPOSIT = 100_000  # đơn vị nhỏ nhất


def _deploy(factory, landlord):
    contract = factory.deploy(args=[], account=landlord)
    return contract


def _transact(contract, method, args=None, value=0, account=None, transaction_context=None):
    if account is not None:
        contract.account = account
    return getattr(contract, method)(args=args).transact(value=value, transaction_context=transaction_context)


def test_open_lease_happy_path():
    landlord = create_account()
    tenant = create_account()
    factory = get_contract_factory("Contract")
    contract = _deploy(factory, landlord)

    receipt = _transact(
        contract,
        "open_lease",
        args=[tenant.address, "https://example.org/movein.jpg", "Tường sạch, sàn mới"],
        value=DEPOSIT,
        account=landlord,
    )
    assert tx_execution_succeeded(receipt)

    total = contract.get_total_leases(args=[]).call()
    assert total == 1

    state = json.loads(contract.get_lease(args=[0]).call())
    assert state["status"] == "OPEN"
    assert state["deposit"] == DEPOSIT
    assert len(state["movein_evidence"]) == 1


def test_open_lease_zero_deposit_rejected():
    landlord = create_account()
    tenant = create_account()
    factory = get_contract_factory("Contract")
    contract = _deploy(factory, landlord)

    receipt = _transact(
        contract,
        "open_lease",
        args=[tenant.address, "https://example.org/movein.jpg", "note"],
        value=0,
        account=landlord,
    )
    assert tx_execution_failed(receipt)


def test_dispute_requires_moveout_evidence():
    landlord = create_account()
    tenant = create_account()
    factory = get_contract_factory("Contract")
    contract = _deploy(factory, landlord)

    _transact(
        contract,
        "open_lease",
        args=[tenant.address, "https://example.org/movein.jpg", "note"],
        value=DEPOSIT,
        account=landlord,
    )
    # Chưa có move-out evidence → lease vẫn OPEN → open_dispute phải fail.
    receipt = _transact(contract, "open_dispute", args=[0, 50_000], account=landlord)
    assert tx_execution_failed(receipt)


def test_deduction_exceeds_deposit_rejected():
    landlord = create_account()
    tenant = create_account()
    factory = get_contract_factory("Contract")
    contract = _deploy(factory, landlord)

    _transact(
        contract,
        "open_lease",
        args=[tenant.address, "https://example.org/movein.jpg", "note"],
        value=DEPOSIT,
        account=landlord,
    )
    _transact(
        contract,
        "submit_moveout_evidence",
        args=[0, "https://example.org/moveout.jpg", "note"],
        account=tenant,
    )
    receipt = _transact(contract, "open_dispute", args=[0, DEPOSIT + 1], account=landlord)
    assert tx_execution_failed(receipt)


def test_stranger_cannot_dispute():
    landlord = create_account()
    tenant = create_account()
    stranger = create_account()
    factory = get_contract_factory("Contract")
    contract = _deploy(factory, landlord)

    _transact(
        contract,
        "open_lease",
        args=[tenant.address, "https://example.org/movein.jpg", "note"],
        value=DEPOSIT,
        account=landlord,
    )
    _transact(
        contract,
        "submit_moveout_evidence",
        args=[0, "https://example.org/moveout.jpg", "note"],
        account=tenant,
    )
    receipt = _transact(contract, "open_dispute", args=[0, 10_000], account=stranger)
    assert tx_execution_failed(receipt)


def test_full_flow_with_adjudication():
    """
    Test tích hợp: cần môi trường có LLM inference.
    Kiểm bất biến: sau adjudicate, tổng withdrawable = deposit, và tiền rút đúng.
    """
    landlord = create_account()
    tenant = create_account()
    factory = get_contract_factory("Contract")
    contract = _deploy(factory, landlord)

    receipt1 = _transact(
        contract,
        "open_lease",
        args=[
            tenant.address,
            "https://example.org/movein.html",
            "Move-in: căn hộ sạch, sơn mới, không hư hỏng",
        ],
        value=DEPOSIT,
        account=landlord,
    )
    assert tx_execution_succeeded(receipt1)

    receipt2 = _transact(
        contract,
        "submit_moveout_evidence",
        args=[
            0,
            "https://example.org/moveout.html",
            "Move-out: vài vết xước nhỏ trên sàn do dùng bình thường",
        ],
        account=tenant,
    )
    assert tx_execution_succeeded(receipt2)

    receipt3 = _transact(contract, "open_dispute", args=[0, 40_000], account=landlord)
    assert tx_execution_succeeded(receipt3)

    context = {
        "validators": [
            {
                "plugin_config": {
                    "mock_web_response": {
                        "nondet_web_request": {
                            "https://example.org/movein.html": "Move-in: căn hộ sạch, sơn mới, không hư hỏng",
                            "https://example.org/moveout.html": "Move-out: vài vết xước nhỏ trên sàn do dùng bình thường"
                        }
                    },
                    "mock_response": {
                        "response": {
                            ".*arbitrator.*": '{"landlord_award": 0, "tenant_refund": 100000, "verdict": "FULL_REFUND", "reason": "No damage shown in evidence"}',
                            ".*reviewing.*": '{"fair_landlord_award": 0, "verdict": "FULL_REFUND"}'
                        }
                    }
                }
            }
        ]
    }
    receipt = _transact(contract, "adjudicate", args=[0], account=landlord, transaction_context=context)
    assert tx_execution_succeeded(receipt)

    state = json.loads(contract.get_lease(args=[0]).call())
    assert state["status"] == "RESOLVED"
    # Bất biến cốt lõi: bảo toàn tiền cọc.
    assert state["verdict_tenant_refund"] + state["verdict_landlord_award"] == DEPOSIT
    assert state["withdrawable_tenant"] + state["withdrawable_landlord"] == DEPOSIT
    assert len(state["verdict_reason"]) > 0

    # Rút tiền: cả hai bên rút phần của mình, lease chuyển CLOSED.
    if state["withdrawable_tenant"] > 0:
        assert tx_execution_succeeded(_transact(contract, "withdraw", args=[0], account=tenant))
    if state["withdrawable_landlord"] > 0:
        assert tx_execution_succeeded(_transact(contract, "withdraw", args=[0], account=landlord))

    final = json.loads(contract.get_lease(args=[0]).call())
    assert final["status"] == "CLOSED"
