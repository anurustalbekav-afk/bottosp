"""Entry point: run the Telegram bot (long-polling) and the Platega webhook server together."""

from __future__ import annotations

import asyncio
import logging
import signal

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiohttp import web

from bot.config import settings
from bot.db import Database, sync_mods_from_disk
from bot.delivery import deliver_order
from bot.handlers import build_router
from bot.platega import PaymentEvent, PlategaClient, make_webhook_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s | %(message)s",
)
log = logging.getLogger("bottosp")


async def _on_payment_event(event: PaymentEvent, *, db: Database, bot: Bot) -> None:
    """Reconcile a Platega webhook event with our orders."""
    if not event.payment_id:
        log.warning("Empty payment id in webhook: %s", event.raw)
        return
    order = await db.get_order_by_payment_id(event.payment_id)
    if order is None:
        log.warning("Webhook for unknown payment id: %s", event.payment_id)
        return

    if event.status == "paid":
        if order.status in {"paid", "delivered"}:
            return
        await db.set_order_status(order.id, "paid")
        try:
            await deliver_order(bot, db, order.id)
        except Exception:
            log.exception("Failed to deliver order %s", order.id)
    elif event.status == "failed":
        if order.status not in {"paid", "delivered"}:
            await db.set_order_status(order.id, "failed")
    # pending -> ignore


async def main() -> None:
    settings.ensure_dirs()

    db = Database(settings.db_path)
    await db.init()

    n = await sync_mods_from_disk(db, settings.mods_dir)
    log.info("Loaded %d mod(s) from %s", n, settings.mods_dir)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(build_router())

    platega = PlategaClient(
        api_url=settings.platega_api_url,
        shop_id=settings.platega_shop_id,
        api_key=settings.platega_api_key,
        webhook_url=settings.platega_webhook_url,
        success_url=settings.platega_success_url,
        fail_url=settings.platega_fail_url,
        payment_method=settings.platega_payment_method,
    )

    # Inject deps into handlers (aiogram 3: dispatcher acts as a context dict;
    # any kwargs are passed to handler functions by name).
    dp["db"] = db
    dp["platega"] = platega
    dp["bot"] = bot

    # Webhook server
    async def on_event(ev: PaymentEvent) -> None:
        await _on_payment_event(ev, db=db, bot=bot)

    web_app = make_webhook_app(on_event, path="/platega/webhook")
    runner = web.AppRunner(web_app)
    await runner.setup()
    site = web.TCPSite(runner, settings.web_host, settings.web_port)
    await site.start()
    log.info("Webhook server listening on %s:%s", settings.web_host, settings.web_port)

    # Graceful shutdown
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            # Signals are not available on Windows for some loops.
            pass

    log.info("Bot started. Polling Telegram...")
    polling = asyncio.create_task(dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types()))

    await stop.wait()
    log.info("Shutting down...")

    polling.cancel()
    try:
        await polling
    except asyncio.CancelledError:
        pass
    await dp.storage.close()
    await bot.session.close()
    await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
