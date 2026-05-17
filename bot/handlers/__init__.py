from aiogram import Router

from .common import router as common_router
from .catalog import router as catalog_router
from .my_mods import router as my_mods_router
from .admin import router as admin_router


def build_router() -> Router:
    r = Router(name="root")
    # admin first (it filters by user_id), then user routes
    r.include_router(admin_router)
    r.include_router(catalog_router)
    r.include_router(my_mods_router)
    r.include_router(common_router)
    return r
