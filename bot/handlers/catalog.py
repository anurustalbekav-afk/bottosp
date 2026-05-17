from __future__ import annotations

import ipaddress
import logging

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from ..db import Database
from ..delivery import deliver_order
from ..emoji import pe
from ..keyboards import (
    cancel_kb,
    catalog_kb,
    main_menu,
    mod_card_kb,
    pay_kb,
)
from ..platega import PlategaClient, PlategaError
from ..states import BuyFlow

log = logging.getLogger(__name__)
router = Router(name="catalog")


def _is_valid_ipv4(value: str) -> bool:
    try:
        ipaddress.IPv4Address(value)
        return True
    except ValueError:
        return False


# --- catalog ----------------------------------------------------------------

@router.callback_query(F.data == "catalog")
async def cb_catalog(cq: CallbackQuery, db: Database) -> None:
    mods = await db.list_mods(only_enabled=True)
    if not mods:
        text, ents = pe(
            "{folder} <b>Каталог пуст</b>\n"
            "{warning} Загляни позже - мы скоро добавим моды."
        )
        await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
        await cq.answer()
        return

    text, ents = pe(
        "{folder} <b>Каталог модов</b>\n"
        "{star} Выбери мод, чтобы прочитать описание и купить."
    )
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=catalog_kb(mods))
    await cq.answer()


@router.callback_query(F.data.startswith("mod:"))
async def cb_mod(cq: CallbackQuery, db: Database) -> None:
    slug = cq.data.split(":", 1)[1]
    mod = await db.get_mod(slug)
    if mod is None or not mod.enabled:
        await cq.answer("Мод недоступен", show_alert=True)
        return

    text, ents = pe(
        f"{{folder}} <b>{mod.title}</b>\n"
        f"\n"
        f"{{note}} {mod.description or 'Описание скоро появится.'}\n"
        f"\n"
        f"{{diamond}} Цена: <b>{mod.price:g} {mod.currency}</b>\n"
        f"{{lock}} Привязка к IP сервера\n"
        f"{{doc}} В архиве только <code>gamemodes/{mod.slug}.amx</code>"
    )
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=mod_card_kb(mod.slug))
    await cq.answer()


# --- buy flow ---------------------------------------------------------------

@router.callback_query(F.data.startswith("buy:"))
async def cb_buy(cq: CallbackQuery, state: FSMContext, db: Database) -> None:
    slug = cq.data.split(":", 1)[1]
    mod = await db.get_mod(slug)
    if mod is None or not mod.enabled:
        await cq.answer("Мод недоступен", show_alert=True)
        return

    await state.set_state(BuyFlow.waiting_ip)
    await state.update_data(slug=slug)

    text, ents = pe(
        f"{{net}} <b>Введите IP вашего SA-MP сервера</b>\n"
        f"\n"
        f"{{warning}} Это IPv4-адрес, к которому будет жёстко привязан мод.\n"
        f"{{lock}} Запустить <code>{mod.slug}.amx</code> на другом IP не получится.\n"
        f"\n"
        f"{{note}} Пример: <code>185.123.45.67</code>"
    )
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=cancel_kb())
    await cq.answer()


@router.callback_query(F.data == "cancel_buy")
async def cb_cancel_buy(cq: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    text, ents = pe("{red} Покупка отменена.")
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
    await cq.answer()


@router.message(BuyFlow.waiting_ip, F.text)
async def on_ip(msg: Message, state: FSMContext, db: Database, platega: PlategaClient) -> None:
    ip = (msg.text or "").strip()
    if not _is_valid_ipv4(ip):
        text, ents = pe(
            "{red} <b>Это не похоже на IPv4-адрес.</b>\n"
            "{note} Введи адрес вида <code>185.123.45.67</code>"
        )
        await msg.answer(text, entities=ents, parse_mode="HTML", reply_markup=cancel_kb())
        return

    data = await state.get_data()
    slug = data.get("slug")
    mod = await db.get_mod(slug) if slug else None
    if mod is None:
        await state.clear()
        text, ents = pe("{red} Мод больше недоступен. Вернись в каталог.")
        await msg.answer(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
        return

    order_id = await db.create_order(
        user_id=msg.from_user.id,
        mod_slug=mod.slug,
        ip_address=ip,
        amount=mod.price,
        currency=mod.currency,
    )

    try:
        payment = await platega.create_transaction(
            amount=mod.price,
            currency=mod.currency,
            order_id=order_id,
            description=f"{mod.title} (order #{order_id})",
        )
    except PlategaError as e:
        log.error("Platega error: %s", e)
        await db.set_order_status(order_id, "failed")
        await state.clear()
        text, ents = pe(
            "{red} <b>Платёжная система временно недоступна.</b>\n"
            "{note} Попробуй ещё раз через минуту или напиши в поддержку."
        )
        await msg.answer(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
        return

    await db.attach_payment(order_id, payment.payment_id, payment.redirect_url)
    await state.clear()

    text, ents = pe(
        f"{{premium}} <b>Заказ #{order_id} создан</b>\n"
        f"\n"
        f"{{folder}} {mod.title}\n"
        f"{{diamond}} К оплате: <b>{mod.price:g} {mod.currency}</b>\n"
        f"{{net}} IP-привязка: <code>{ip}</code>\n"
        f"\n"
        f"{{lightning}} Нажми кнопку ниже, чтобы перейти к оплате.\n"
        f"{{check}} После оплаты архив придёт сюда автоматически."
    )
    await msg.answer(text, entities=ents, parse_mode="HTML", reply_markup=pay_kb(payment.redirect_url, order_id))


# --- post-payment manual checks --------------------------------------------

@router.callback_query(F.data.startswith("check:"))
async def cb_check(cq: CallbackQuery, db: Database, bot: Bot) -> None:
    try:
        order_id = int(cq.data.split(":", 1)[1])
    except ValueError:
        await cq.answer()
        return

    order = await db.get_order(order_id)
    if order is None or order.user_id != cq.from_user.id:
        await cq.answer("Заказ не найден", show_alert=True)
        return

    if order.status == "delivered":
        await cq.answer("Архив уже отправлен", show_alert=True)
        return
    if order.status == "paid":
        await cq.answer("Оплата получена, собираем архив...")
        await deliver_order(bot, db, order.id)
        return
    if order.status == "failed":
        await cq.answer("Оплата не прошла", show_alert=True)
        return

    await cq.answer("Платёж ещё не подтверждён. Попробуй через минуту.", show_alert=True)


@router.callback_query(F.data.startswith("cancelord:"))
async def cb_cancel_order(cq: CallbackQuery, db: Database) -> None:
    try:
        order_id = int(cq.data.split(":", 1)[1])
    except ValueError:
        await cq.answer()
        return

    order = await db.get_order(order_id)
    if order is None or order.user_id != cq.from_user.id:
        await cq.answer("Заказ не найден", show_alert=True)
        return
    if order.status not in {"pending"}:
        await cq.answer("Этот заказ уже нельзя отменить", show_alert=True)
        return

    await db.set_order_status(order_id, "cancelled")
    text, ents = pe("{red} Заказ отменён.")
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
    await cq.answer()
