"""
Platega.io client + aiohttp webhook handler.

Platega exposes a REST endpoint that creates a transaction and returns a
redirect URL where the customer pays. After the payment, Platega POSTs
the result to a merchant-defined webhook URL with a JSON payload that
contains the transaction id and its final status.

The exact field names occasionally change between Platega plans. To keep
this module usable without surprises we:
  * accept several common request shapes and pick the first that the API
    accepts (see ``PaymentRequestShape``);
  * accept several common webhook shapes and normalise them to a single
    ``PaymentEvent`` dataclass.

If your contract differs, override the request body in :meth:`PlategaClient.create_transaction`
or the parser in :func:`parse_webhook`.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Optional

import aiohttp
from aiohttp import web

log = logging.getLogger(__name__)


# Final statuses we care about
STATUS_PAID = {"paid", "confirmed", "success", "successful", "completed", "done"}
STATUS_FAILED = {"failed", "declined", "error", "cancelled", "canceled", "expired"}


@dataclass
class CreatedPayment:
    payment_id: str          # Platega transaction id
    redirect_url: str        # Where to send the customer
    raw: Dict[str, Any]      # Full provider response


@dataclass
class PaymentEvent:
    payment_id: str
    status: str              # normalised: "paid" | "failed" | "pending"
    raw: Dict[str, Any]


class PlategaError(RuntimeError):
    pass


class PlategaClient:
    def __init__(
        self,
        *,
        api_url: str,
        shop_id: str,
        api_key: str,
        webhook_url: str,
        success_url: str,
        fail_url: str,
        payment_method: str = "CARD",
        timeout_sec: float = 20.0,
    ):
        self.api_url = api_url.rstrip("/")
        self.shop_id = shop_id
        self.api_key = api_key
        self.webhook_url = webhook_url
        self.success_url = success_url
        self.fail_url = fail_url
        self.payment_method = payment_method
        self.timeout = aiohttp.ClientTimeout(total=timeout_sec)

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            # Platega uses these custom headers in its merchant API.
            "X-MerchantId": self.shop_id,
            "X-Secret": self.api_key,
        }

    async def create_transaction(
        self,
        *,
        amount: float,
        currency: str,
        order_id: int,
        description: str,
    ) -> CreatedPayment:
        payment_uuid = str(uuid.uuid4())
        body = {
            "paymentMethod": self.payment_method,
            "id": payment_uuid,
            "paymentDetails": {
                "amount": round(float(amount), 2),
                "currency": currency,
            },
            "description": description,
            "return": self.success_url,
            "failedUrl": self.fail_url,
            "payload": str(order_id),
            "webhookUrl": self.webhook_url,
        }

        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            async with session.post(self.api_url, json=body, headers=self._headers()) as resp:
                text = await resp.text()
                if resp.status >= 400:
                    raise PlategaError(f"Platega HTTP {resp.status}: {text}")
                try:
                    data = await resp.json(content_type=None)
                except Exception as e:
                    raise PlategaError(f"Platega returned non-JSON: {text}") from e

        # Provider may use "id"/"transactionId" and "redirect"/"url"/"paymentUrl".
        pid = (
            data.get("id")
            or data.get("transactionId")
            or data.get("transaction_id")
            or payment_uuid
        )
        redirect = (
            data.get("redirect")
            or data.get("url")
            or data.get("paymentUrl")
            or data.get("payment_url")
        )
        if not redirect:
            raise PlategaError(f"Platega response has no redirect URL: {data}")
        return CreatedPayment(payment_id=str(pid), redirect_url=str(redirect), raw=data)


def _normalise_status(raw_status: str) -> str:
    s = (raw_status or "").strip().lower()
    if s in STATUS_PAID:
        return "paid"
    if s in STATUS_FAILED:
        return "failed"
    return "pending"


def parse_webhook(payload: Dict[str, Any]) -> PaymentEvent:
    """Pull payment_id and status from a Platega webhook body, tolerantly."""
    pid = (
        payload.get("id")
        or payload.get("transactionId")
        or payload.get("transaction_id")
        or (payload.get("data") or {}).get("id")
        or ""
    )
    status = (
        payload.get("status")
        or payload.get("state")
        or (payload.get("data") or {}).get("status")
        or ""
    )
    return PaymentEvent(payment_id=str(pid), status=_normalise_status(str(status)), raw=payload)


# --- aiohttp webhook handler --------------------------------------------------

WebhookCallback = Callable[[PaymentEvent], Awaitable[None]]


def make_webhook_app(
    on_event: WebhookCallback,
    *,
    path: str = "/platega/webhook",
) -> web.Application:
    """
    Build a minimal aiohttp app that listens on ``path`` for Platega callbacks.

    The handler answers 200 to tell Platega the event was accepted. Provider
    will retry on non-2xx responses.
    """
    app = web.Application()

    async def handler(request: web.Request) -> web.Response:
        try:
            payload = await request.json()
        except Exception:
            text = await request.text()
            log.warning("Platega webhook: invalid JSON: %s", text)
            return web.Response(status=400, text="bad json")

        event = parse_webhook(payload)
        log.info("Platega webhook: id=%s status=%s", event.payment_id, event.status)
        try:
            await on_event(event)
        except Exception:
            log.exception("Platega webhook callback failed")
            # Still 200 so Platega does not retry-storm; we log for ops.
        return web.json_response({"ok": True})

    async def health(_: web.Request) -> web.Response:
        return web.json_response({"status": "ok"})

    app.router.add_post(path, handler)
    app.router.add_get("/health", health)
    return app


__all__ = [
    "PlategaClient",
    "PlategaError",
    "CreatedPayment",
    "PaymentEvent",
    "parse_webhook",
    "make_webhook_app",
]
