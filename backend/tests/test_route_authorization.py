"""Every API route is either public or authenticated; admin routes are explicit."""
from fastapi.routing import APIRoute

from app.main import app

PUBLIC = {
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/health/db"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
}

ADMIN = {
    ("POST", "/api/v1/auth/users"),
    ("GET", "/api/v1/auth/users"),
    ("GET", "/api/v1/audit/logs"),
    ("POST", "/api/v1/accounts"),
    ("PATCH", "/api/v1/accounts/{account_id}"),
    ("POST", "/api/v1/accounting/journal-entries"),
    ("POST", "/api/v1/accounting/journal-entries/{entry_id}/reversal"),
    ("POST", "/api/v1/accounting/opening-balances"),
    ("POST", "/api/v1/accounting/fiscal-years"),
    ("POST", "/api/v1/accounting/fiscal-years/{fiscal_year_id}/close"),
    ("POST", "/api/v1/inventory-movements/adjustments"),
    ("PUT", "/api/v1/business-profile"),
    ("GET", "/api/v1/business-profile/integrations"),
    ("PUT", "/api/v1/business-profile/integrations"),
    ("GET", "/api/v1/business-profile/inventory-settings"),
    ("PUT", "/api/v1/business-profile/inventory-settings"),
    ("POST", "/api/v1/stock-transfers"),
    ("PUT", "/api/v1/stock-transfers/{transfer_id}"),
    ("DELETE", "/api/v1/stock-transfers/{transfer_id}"),
}


def _dependencies(route: APIRoute) -> set[str]:
    names: set[str] = set()

    def walk(dependency) -> None:
        names.add(getattr(dependency.call, "__name__", str(dependency.call)))
        for child in dependency.dependencies:
            walk(child)

    walk(route.dependant)
    return names


def test_only_health_and_token_endpoints_are_public():
    unprotected = set()
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in route.methods:
            key = (method, route.path)
            names = _dependencies(route)
            if not names & {"get_current_user", "get_current_admin"}:
                unprotected.add(key)
    assert unprotected == PUBLIC


def test_admin_only_routes_require_admin():
    admin_routes = set()
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        names = _dependencies(route)
        if "get_current_admin" in names:
            for method in route.methods:
                admin_routes.add((method, route.path))
    assert admin_routes == ADMIN
