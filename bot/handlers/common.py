from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart, Command
from aiogram.types import CallbackQuery, Message

from ..config import settings
from ..db import Database
from ..emoji import pe
from ..keyboards import main_menu


router = Router(name="common")


def _greeting(first_name: str) -> tuple[str, list]:
    title = settings.shop_title
    return pe(
        f"{{fire}} <b>{title}</b>\n"
        f"\n"
        f"{{person}} Привет, <b>{first_name}</b>!\n"
        f"{{premium}} Здесь ты можешь купить готовые гейммоды для SA-MP / open.mp\n"
        f"с автоматической {{lock}} <b>привязкой к IP</b> твоего сервера.\n"
        f"\n"
        f"{{folder}} Каталог модов\n"
        f"{{doc}} Доступ к ранее купленным сборкам\n"
        f"{{lightning}} Мгновенная компиляция и выдача архива\n"
    )


@router.message(CommandStart())
async def cmd_start(msg: Message, db: Database) -> None:
    await db.upsert_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
    text, ents = _greeting(msg.from_user.first_name or "друг")
    await msg.answer(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())


@router.message(Command("menu"))
async def cmd_menu(msg: Message) -> None:
    text, ents = _greeting(msg.from_user.first_name or "друг")
    await msg.answer(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())


@router.callback_query(F.data == "back_main")
async def cb_back_main(cq: CallbackQuery) -> None:
    text, ents = _greeting(cq.from_user.first_name or "друг")
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
    await cq.answer()


@router.callback_query(F.data == "support")
async def cb_support(cq: CallbackQuery) -> None:
    user = settings.support_username or "—"
    text, ents = pe(
        f"{{shield}} <b>Поддержка</b>\n"
        f"\n"
        f"{{net}} Если возникли вопросы по покупке, оплате или работе мода - напиши в поддержку:\n"
        f"{{person}} @{user}\n"
        f"\n"
        f"{{warning}} Перед обращением подготовь номер заказа и IP, который ты указал при покупке."
    )
    await cq.message.edit_text(text, entities=ents, parse_mode="HTML", reply_markup=main_menu())
    await cq.answer()
