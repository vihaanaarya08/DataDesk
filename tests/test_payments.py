import httpx
import pytest

from core.payments import FetVerifier, fet_to_afet

WALLET = "fetch1provider000000000000000000000000000"


def _tx(to=WALLET, amount="500000000000000000", denom="atestfet", code=0, ts="2026-12-12T08:00:00Z"):
    return {
        "tx": {"body": {"messages": [{
            "@type": "/cosmos.bank.v1beta1.MsgSend", "from_address": "fetch1buyer", "to_address": to,
            "amount": [{"denom": denom, "amount": amount}],
        }]}},
        "tx_response": {"code": code, "timestamp": ts},
    }


def _verifier(responder, now="2026-12-12T08:05:00Z"):
    return FetVerifier(
        lcd_url="https://rest-dorado.fetch.ai", transport=httpx.MockTransport(responder),
        attempts=2, delay_s=0, clock=lambda: now,
    )


def test_fet_to_afet_is_exact():
    assert fet_to_afet("0.5") == 500_000_000_000_000_000
    assert fet_to_afet("1") == 10**18


@pytest.mark.asyncio
async def test_valid_payment_is_accepted():
    v = _verifier(lambda r: httpx.Response(200, json=_tx()))
    ok, reason = await v.verify("ABC123", WALLET, "0.5")
    assert ok, reason
    receipt = v.receipt("abc123")
    assert receipt.payer == "fetch1buyer" and receipt.amount_afet == fet_to_afet("0.5")
    assert receipt.denom == "atestfet"


@pytest.mark.asyncio
async def test_overpayment_is_fine_underpayment_is_not():
    assert (await _verifier(lambda r: httpx.Response(200, json=_tx(amount="900000000000000000"))).verify("AAAA01", WALLET, "0.5"))[0]
    ok, reason = await _verifier(lambda r: httpx.Response(200, json=_tx(amount="1"))).verify("AAAA02", WALLET, "0.5")
    assert not ok and "amount" in reason


@pytest.mark.asyncio
async def test_wrong_recipient_failed_tx_and_old_tx_rejected():
    assert not (await _verifier(lambda r: httpx.Response(200, json=_tx(to="fetch1someoneelse"))).verify("BBBB01", WALLET, "0.5"))[0]
    assert not (await _verifier(lambda r: httpx.Response(200, json=_tx(code=5))).verify("BBBB02", WALLET, "0.5"))[0]
    ok, reason = await _verifier(lambda r: httpx.Response(200, json=_tx(ts="2026-12-11T08:00:00Z"))).verify("BBBB03", WALLET, "0.5")
    assert not ok and "old" in reason


@pytest.mark.asyncio
async def test_replay_of_same_tx_is_rejected():
    v = _verifier(lambda r: httpx.Response(200, json=_tx()))
    assert (await v.verify("ABCDEF99", WALLET, "0.5"))[0]
    ok, reason = await v.verify("abcdef99", WALLET, "0.5")
    assert not ok and "already used" in reason


@pytest.mark.asyncio
async def test_not_found_after_retries_and_bad_hash():
    v = _verifier(lambda r: httpx.Response(404, json={}))
    ok, reason = await v.verify("DEADBEEF", WALLET, "0.5")
    assert not ok and "not found" in reason
    ok, reason = await v.verify("../../etc", WALLET, "0.5")
    assert not ok and "invalid" in reason


@pytest.mark.asyncio
async def test_query_hits_lcd_tx_endpoint():
    seen = []

    def responder(r):
        seen.append(str(r.url))
        return httpx.Response(200, json=_tx())

    await _verifier(responder).verify("ABC123", WALLET, "0.5")
    assert seen[0] == "https://rest-dorado.fetch.ai/cosmos/tx/v1beta1/txs/ABC123"
