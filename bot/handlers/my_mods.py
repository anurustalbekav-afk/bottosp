from __future__ import annotations

from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, FSInputFile

from ..config import settings
from ..db import Database
from ..delivery import deliver_order
from ..emoji import pe
from ..keyboards import main_menu, my_mods_kb


router = Router(name="my_mods")


@router.callback_query(F.data == "my_mods")
async def cb_my_mods(cq: CallbackQuery, db: Database) -> None:
    orders = await db.list_user_paid_orders(cq.from_user.id)
    if not orders:
        text, ents = pe(
            "{doc} <b>У тебя пока нет купленных модов.</b>\n"
            "{folder} Загляни в каталог и выбери что-нибудь."
        )
        await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
        await cq.answer()
        return

    text, ents = pe(
        "{doc} <b>Твои моды</b>\n"
        "{refresh} Жми на любой, чтобы получить архив повторно."
    )
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=my_mods_kb(orders))
    await cq.answer()


@router.callback_query(F.data.startswith("resend:"))
async def cb_resend(cq: CallbackQuery, db: Database, bot: Bot) -> None:
    try:
        order_id = int(cq.data.split(":", 1)[1])
    except ValueError:
        await cq.answer()
        return

    order = await db.get_order(order_id)
    if order is None or order.user_id != cq.from_user.id:
        await cq.answer("Заказ не найден", show_alert=True)
        return
    if order.status not in {"paid", "delivered"}:
        await cq.answer("По этому заказу нет оплаченного мода", show_alert=True)
        return

    # If a previous archive still exists, send it directly; otherwise rebuild.
    if order.archive_path and Path(order.archive_path).is_file():
        text, ents = pe(
            f"{{folder}} <b>{order.mod_slug}</b>\n"
            f"{{lock}} IP: <code>{order.ip_address}</code>"
        )
        await bot.send_document(
            chat_id=order.user_id,
            document=FSInputFile(order.archive_path),
            caption=text,
            caption_entities=ents,
            parse_mode="HTML",
        )
        await cq.answer("Отправил архив")
        return

    await cq.answer("Пере-собираю архив...")
    await deliver_order(bot, db, order.id)
