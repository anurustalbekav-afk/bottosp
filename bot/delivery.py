"""High-level operation: compile + send the archive to the buyer."""

from __future__ import annotations

import logging
from pathlib import Path

from aiogram import Bot
from aiogram.types import FSInputFile

from .compiler import build_mod
from .config import settings
from .db import Database
from .emoji import pe

log = logging.getLogger(__name__)


async def deliver_order(bot: Bot, db: Database, order_id: int) -> bool:
    """Compile the mod for the order's IP, then send the archive. Idempotent."""
    order = await db.get_order(order_id)
    if order is None:
        log.warning("deliver_order: order %s not found", order_id)
        return False

    if order.status not in {"paid", "delivered"}:
        log.info("deliver_order: order %s status=%s, skip", order_id, order.status)
        return False

    if order.status == "delivered" and order.archive_path and Path(order.archive_path).is_file():
        # Already delivered, nothing to do.
        return True

    mod = await db.get_mod(order.mod_slug)
    if mod is None:
        log.error("deliver_order: mod %s vanished", order.mod_slug)
        text, ents = pe(
            "{red} <b>Внутренняя ошибка</b>\n"
            "Мод недоступен. Свяжитесь с поддержкой и сообщите номер заказа."
        )
        await bot.send_message(order.user_id, text, entities=ents, parse_mode="HTML")
        return False

    # Notify build started
    text, ents = pe(
        "{lightning} <b>Идёт компиляция</b>\n"
        f"{{folder}} <code>{mod.title}</code>\n"
        f"{{net}} IP: <code>{order.ip_address}</code>\n"
        "{clock} Это займёт несколько секунд..."
    )
    await bot.send_message(order.user_id, text, entities=ents, parse_mode="HTML")

    result = await build_mod(
        mods_dir=settings.mods_dir,
        slug=mod.slug,
        entry_filename=mod.entry,
        ip_address=order.ip_address,
        pawncc_path=settings.pawncc_path,
        include_dirs=settings.pawn_include_dirs,
        builds_dir=settings.builds_dir,
    )

    if not result.ok or result.archive_path is None:
        log.error("Build failed for order %s: %s", order_id, result.log[:2000])
        text, ents = pe(
            "{red} <b>Сборка не удалась</b>\n"
            "Свяжитесь с поддержкой - мы перевыпустим архив без повторной оплаты.\n"
            f"{{doc}} Заказ #{order.id}"
        )
        await bot.send_message(order.user_id, text, entities=ents, parse_mode="HTML")
        return False

    await db.set_order_archive(order.id, str(result.archive_path))

    caption_text, caption_ents = pe(
        "{green} <b>Готово!</b>\n"
        f"{{folder}} <b>{mod.title}</b>\n"
        f"{{lock}} IP-привязка: <code>{order.ip_address}</code>\n"
        f"{{doc}} Внутри архива: <code>gamemodes/{mod.slug}.amx</code>\n"
        "\n"
        "{warning} Мод запустится только если в server.cfg указан "
        f"<code>bind {order.ip_address}</code>."
    )

    await bot.send_document(
        chat_id=order.user_id,
        document=FSInputFile(result.archive_path),
        caption=caption_text,
        caption_entities=caption_ents,
        parse_mode="HTML",
    )

    await db.set_order_status(order.id, "delivered")
    return True
