import os
import tempfile
from pathlib import Path

# pytest imports this package before conftest.py.
# Settings are read at import time, so point them at a throwaway database before the app is imported.
_DB_DIR = tempfile.mkdtemp(prefix="techparity-tests-")
os.environ["ENV"] = "dev"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_DB_DIR) / 'test.db'}"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["BCRYPT_ROUNDS"] = "4"
# API tests use the fast rule engine and never call the real Claude API, even if backend/.env holds a key.
# Engine tests call the Claude (mocked) and semantic engines directly.
os.environ["SCAN_ENGINE"] = "rules"
