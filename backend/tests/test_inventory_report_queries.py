from sqlalchemy import event

from app.database import SessionLocal, engine
from app.models.category import Category
from app.models.product import Product
from app.services.reports import get_inventory_report


def _seed(prefix: str, count: int) -> None:
    db = SessionLocal()
    try:
        for i in range(count):
            category = Category(name=f"{prefix} cat {i}")
            db.add(category)
            db.flush()
            db.add(Product(name=f"{prefix} product {i}", category_id=category.id))
        db.commit()
    finally:
        db.close()


def _count_queries() -> int:
    statements: list[str] = []

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        db = SessionLocal()
        try:
            get_inventory_report(db)
        finally:
            db.close()
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)
    return len(statements)


def test_inventory_report_resolves_categories_without_a_query_per_row(client):
    _seed("small", 2)
    queries_for_two = _count_queries()

    _seed("large", 6)
    queries_for_eight = _count_queries()

    # More products must not mean more queries: that was the N+1 this guards.
    assert queries_for_eight == queries_for_two
    assert queries_for_two <= 4

    db = SessionLocal()
    try:
        categories = {item["category"] for item in get_inventory_report(db)["items"]}
    finally:
        db.close()
    assert any(name and name.startswith("large cat") for name in categories)
