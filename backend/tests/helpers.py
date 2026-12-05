from sqlalchemy import text
from app.database.session import Base, engine, init_db, SessionLocal
from app.services.bootstrap_service import bootstrap_rbac_and_defaults


def reset_test_database():
    with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            conn.execute(text("PRAGMA foreign_keys=OFF;"))
        Base.metadata.drop_all(bind=conn)
        if engine.dialect.name == "sqlite":
            conn.execute(text("PRAGMA foreign_keys=ON;"))
    init_db()
    db = SessionLocal()
    try:
        bootstrap_rbac_and_defaults(db)
    finally:
        db.close()
