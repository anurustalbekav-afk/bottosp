from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ..config import settings
from ..db import Database, sync_mods_from_disk
from ..emoji import pe
from ..keyboards import admin_menu, admin_mod_row


router = Router(name="admin")


def _is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


@router.message(Command("admin"))
async def cmd_admin(msg: Message) -> None:
    if not _is_admin(msg.from_user.id):
        return
    text, ents = pe(
        "{crown} <b>Админ-панель</b>\n"
        "{folder} Управляй модами и подгружай новые с диска."
    )
    await msg.answer(text, entities=ents, parse_mode="HTML", reply_markup=admin_menu())


@router.callback_query(F.data == "adm:close")
async def cb_close(cq: CallbackQuery) -> None:
    if not _is_admin(cq.from_user.id):
        return
    await cq.message.delete()
    await cq.answer()


@router.callback_query(F.data == "adm:list")
async def cb_list(cq: CallbackQuery, db: Database) -> None:
    if not _is_admin(cq.from_user.id):
        return
    mods = await db.list_mods(only_enabled=False)
    if not mods:
        text, ents = pe(
            "{folder} <b>Модов в базе нет.</b>\n"
            "{refresh} Положи их в <code>data/mods/&lt;slug&gt;/</code> и нажми 'Пере-сканировать'."
        )
        await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=admin_menu())
        await cq.answer()
        return

    lines = ["{crown} <b>Все моды</b>", ""]
    for m in mods:
        flag = "{green}" if m.enabled else "{red}"
        lines.append(f"{flag} <code>{m.slug}</code> - {m.title} - {m.price:g} {m.currency}")
    text, ents = pe("\n".join(lines))

    # Build rows for each mod
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    rows = []
    for m in mods:
        rows.append([InlineKeyboardButton(text=f"\u2699 {m.slug}", callback_data=f"adm:mod:{m.slug}")])
    rows.append([InlineKeyboardButton(text="\u2B05\uFE0F Назад", callback_data="adm:back")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)

    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=kb)
    await cq.answer()


@router.callback_query(F.data == "adm:back")
async def cb_back(cq: CallbackQuery) -> None:
    if not _is_admin(cq.from_user.id):
        return
    text, ents = pe("{crown} <b>Админ-панель</b>")
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=admin_menu())
    await cq.answer()


@router.callback_query(F.data.startswith("adm:mod:"))
async def cb_mod(cq: CallbackQuery, db: Database) -> None:
    if not _is_admin(cq.from_user.id):
        return
    slug = cq.data.split(":", 2)[2]
    mod = await db.get_mod(slug)
    if mod is None:
        await cq.answer("Не найден", show_alert=True)
        return
    text, ents = pe(
        f"{{folder}} <b>{mod.title}</b>\n"
        f"{{doc}} slug: <code>{mod.slug}</code>\n"
        f"{{diamond}} {mod.price:g} {mod.currency}\n"
        f"{{note}} entry: <code>{mod.entry}</code>\n"
        f"\n"
        f"{mod.description or '-'}"
    )
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=admin_mod_row(mod))
    await cq.answer()


@router.callback_query(F.data.startswith("adm:toggle:"))
async def cb_toggle(cq: CallbackQuery, db: Database) -> None:
    if not _is_admin(cq.from_user.id):
        return
    slug = cq.data.split(":", 2)[2]
    mod = await db.get_mod(slug)
    if mod is None:
        await cq.answer("Не найден", show_alert=True)
        return
    await db.set_mod_enabled(slug, not mod.enabled)
    await cq.answer("Готово")
    # Refresh card
    cq.data = f"adm:mod:{slug}"
    await cb_mod(cq, db)


@router.callback_query(F.data.startswith("adm:del:"))
async def cb_del(cq: CallbackQuery, db: Database) -> None:
    if not _is_admin(cq.from_user.id):
        return
    slug = cq.data.split(":", 2)[2]
    await db.delete_mod(slug)
    await cq.answer("Удалён")
    cq.data = "adm:list"
    await cb_list(cq, db)


@router.callback_query(F.data == "adm:rescan")
async def cb_rescan(cq: CallbackQuery, db: Database) -> None:
    if not _is_admin(cq.from_user.id):
        return
    n = await sync_mods_from_disk(db, settings.mods_dir)
    text, ents = pe(f"{{green}} Пере-сканирование завершено. Загружено модов: <b>{n}</b>")
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=admin_menu())
    await cq.answer()
