import os
import sys
from pathlib import Path


backend_dir = Path(__file__).resolve().parent.parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

os.environ.setdefault("CAREERMATE_DB_PATH", "/tmp/careermate.db")

from app.main import app
