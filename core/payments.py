"""Verify testnet FET payments (Fetch.ai payment protocol, payment_method "fet_direct").

The buyer sends FET on the Dorado testnet and a CommitPayment with the tx hash. We look the tx up on the
ledger's REST (LCD) API and accept it only if: it succeeded, it sends >= the price to our wallet, it's recent,
and the same tx hash has not been used before. Integer atto-FET maths, no floats.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable

import httpx

DORADO_LCD = "https://rest-dorado.fetch.ai"
FET_DENOMS = {"atestfet", "afet"}  # testnet / mainnet atto denominations (1e18)
MAX_AGE = timedelta(hours=1)
_HASH = re.compile(r"^[A-Fa-f0-9]{6,128}$")


def fet_to_afet(amount: str) -> int:
    return int(Decimal(amount) * (10**18))


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Receipt:
    payer: str
    amount_afet: int
    denom: str


class FetVerifier:
    def __init__(
        self,
        lcd_url: str = DORADO_LCD,
        transport: httpx.AsyncBaseTransport | None = None,
        attempts: int = 5,
        delay_s: float = 2.0,
        clock: Callable[[], str] = _now_iso,
    ) -> None:
        self._lcd = lcd_url.rstrip("/")
        self._transport = transport
        self._attempts = attempts
        self._delay = delay_s
        self._clock = clock
        self._used: set[str] = set()
        self.receipts: dict[str, Receipt] = {}
        self._lock = asyncio.Lock()

    async def _fetch(self, tx_hash: str) -> dict[str, Any] | None:
        async with httpx.AsyncClient(timeout=8, transport=self._transport) as client:
            for attempt in range(self._attempts):
                resp = await client.get(f"{self._lcd}/cosmos/tx/v1beta1/txs/{tx_hash}")
                if resp.status_code == 200:
                    return resp.json()
                if attempt + 1 < self._attempts:  # 404 usually means "not indexed yet"
                    await asyncio.sleep(self._delay)
        return None

    async def verify(self, tx_hash: str, recipient: str, amount_fet: str) -> tuple[bool, str]:
        tx_hash = (tx_hash or "").strip()
        if not _HASH.match(tx_hash):
            return False, "invalid transaction hash"
        key = tx_hash.upper()
        async with self._lock:
            if key in self._used:
                return False, "transaction already used for another job"
            self._used.add(key)  # reserve now so concurrent duplicates can't both pass
        ok, reason = await self._check(tx_hash, recipient, amount_fet)
        if not ok:
            async with self._lock:
                self._used.discard(key)
        return ok, reason

    async def _check(self, tx_hash: str, recipient: str, amount_fet: str) -> tuple[bool, str]:
        try:
            data = await self._fetch(tx_hash)
        except httpx.HTTPError as exc:
            return False, f"ledger unreachable ({type(exc).__name__})"
        if not data:
            return False, "transaction not found on the ledger"
        resp = data.get("tx_response") or {}
        if int(resp.get("code", 0) or 0) != 0:
            return False, "transaction failed on-chain"
        ts = resp.get("timestamp")
        if ts and _parse_ts(self._clock()) - _parse_ts(ts) > MAX_AGE:
            return False, "transaction is too old (over 1 hour)"
        need = fet_to_afet(amount_fet)
        paid, payer, denom = 0, "", ""
        for msg in ((data.get("tx") or {}).get("body") or {}).get("messages") or []:
            if "MsgSend" not in (msg.get("@type") or "") or msg.get("to_address") != recipient:
                continue
            for coin in msg.get("amount") or []:
                if (coin.get("denom") or "").lower() in FET_DENOMS and str(coin.get("amount", "")).isdigit():
                    paid += int(coin["amount"])
                    payer, denom = msg.get("from_address") or payer, coin["denom"]
        if paid == 0:
            return False, "no FET transfer to DataDesk's wallet in that transaction"
        if paid < need:
            return False, f"amount too low: got {Decimal(paid) / 10**18} FET, need {amount_fet} FET"
        self.receipts[tx_hash.upper()] = Receipt(payer=payer, amount_afet=paid, denom=denom)
        return True, "ok"

    def receipt(self, tx_hash: str) -> Receipt | None:
        """Who paid and how much, for a verified transaction (used to refund failed jobs)."""
        return self.receipts.get((tx_hash or "").strip().upper())
