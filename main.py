import sys
from pathlib import Path

# Add app folder to sys.path so subpackage imports resolve cleanly
sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))

from app.main import app
