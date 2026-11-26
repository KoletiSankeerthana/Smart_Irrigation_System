"""Root FastAPI entry point for KrishiJal.

Enables running from either the repository root or backend folder:
    uvicorn main:app --reload --host 127.0.0.1 --port 8000
    uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
    python main.py
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
VENV_PACKAGES = os.path.join(BACKEND_DIR, "venv", "Lib", "site-packages")

for p in (VENV_PACKAGES, BASE_DIR, BACKEND_DIR):
    if os.path.exists(p) and p not in sys.path:
        sys.path.insert(0, p)

from app.main import app  # noqa: E402, F401

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
