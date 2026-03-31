"""
Storage facade — selects the backend based on STORAGE_BACKEND env var.

Usage everywhere else in the codebase:
    from app.storage.store import save_order, get_orders_for_date, ...

Switching from memory to Sheets requires only a .env change.
"""

from app.config import settings

if settings.storage_backend == "sheets":
    from app.storage.sheets_store import (  # noqa: F401
        save_order,
        get_orders_for_date,
        get_all_orders,
        get_flagged_orders,
        clear_all,
    )
else:
    from app.storage.memory_store import (  # noqa: F401
        save_order,
        get_orders_for_date,
        get_all_orders,
        get_flagged_orders,
        clear_all,
    )
