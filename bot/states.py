from aiogram.fsm.state import State, StatesGroup


class BuyFlow(StatesGroup):
    waiting_ip = State()


class AdminAddMod(StatesGroup):
    slug = State()
    title = State()
    price = State()
    description = State()
