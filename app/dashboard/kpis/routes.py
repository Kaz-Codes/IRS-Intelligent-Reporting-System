from app.dashboard.kpis.router import router
from app.dashboard.kpis import stores_route  # noqa: F401  (registers GET /kpis/stores)
from app.dashboard.kpis import imports_route  # noqa: F401  (registers GET /kpis/imports)
from app.dashboard.kpis import logistics_route  # noqa: F401  (registers GET /kpis/logistics)
from app.dashboard.kpis import purchases_route  # noqa: F401  (registers GET /kpis/purchases)
