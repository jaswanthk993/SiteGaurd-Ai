import os
from pathlib import Path

# Isolate pytest from the development/demo database
_TEST_DB = Path(__file__).resolve().parent / "test_siteguard.db"
os.environ["SITEGUARD_DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
