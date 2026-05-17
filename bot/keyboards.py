"""Inline keyboards. Note: Telegram does not allow custom_emoji entities on
button labels, so we use the raw glyphs here (same characters that map to
the premium IDs). Premium users still see them as regular emojis on buttons,
but inside messages everything is rendered via custom_emoji entities."""

from __future__ import annotations

from typing import Iterable

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from .db import Mod, Order


# --- main menu ---------------------------------------------------------------

def main_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="\U0001F4C1 Каталог модов", callback_data="catalog")],
        [InlineKeyboardButton(text="\U0001F4C4 Мои моды", callback_data="my_mods")],
        [InlineKeyboardButton(text="\U0001F50C Поддержка", callback_data="support")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


# --- catalog -----------------------------------------------------------------

def catalog_kb(mods: Iterable[Mod]) -> InlineKeyboardMarkup:
    rows = []
    for m in mods:
        rows.append([
            InlineKeyboardButton(
                text=f"\U0001F4C2 {m.title}  -  {m.price:g} {m.currency}",
                callback_data=f"mod:{m.slug}",
            )
        ])
    rows.append([InlineKeyboardButton(text="\u2B05\uFE0F Назад", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mod_card_kb(slug: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="\U0001F4B0 Купить", callback_data=f"buy:{slug}")],
        [InlineKeyboardButton(text="\u2B05\uFE0F В каталог", callback_data="catalog")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="\u274C Отмена", callback_data="cancel_buy")]
    ])


def pay_kb(payment_url: str, order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="\U0001F4B3 Перейти к оплате", url=payment_url)],
        [InlineKeyboardButton(text="\U0001F504 Я оплатил - проверить", callback_data=f"check:{order_id}")],
        [InlineKeyboardButton(text="\u274C Отменить заказ", callback_data=f"cancelord:{order_id}")],
    ])


def my_mods_kb(orders: Iterable[Order]) -> InlineKeyboardMarkup:
    rows = []
    for o in orders:
        rows.append([
            InlineKeyboardButton(
                text=f"\U0001F4C4 #{o.id} - {o.mod_slug} ({o.ip_address})",
                callback_data=f"resend:{o.id}",
            )
        ])
    rows.append([InlineKeyboardButton(text="\u2B05\uFE0F Назад", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# --- admin -------------------------------------------------------------------

def admin_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="\U0001F4C1 Список модов", callback_data="adm:list")],
        [InlineKeyboardButton(text="\U0001F504 Пере-сканировать диск", callback_data="adm:rescan")],
        [InlineKeyboardButton(text="\u2B05\uFE0F Закрыть", callback_data="adm:close")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_mod_row(mod: Mod) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=("\u2705 Включён" if mod.enabled else "\u274C Выключен"),
                callback_data=f"adm:toggle:{mod.slug}",
            ),
            InlineKeyboardButton(text="\U0001F5D1 Удалить", callback_data=f"adm:del:{mod.slug}"),
        ],
        [InlineKeyboardButton(text="\u2B05\uFE0F Назад", callback_data="adm:list")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)
