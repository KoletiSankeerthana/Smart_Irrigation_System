"""Root main module entry point for KrishiJal FastAPI backend.

Allows running either:
    uvicorn main:app --reload --host 127.0.0.1 --port 8000
or:
    uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
or directly:
    python main.py
"""
import os
import sys

# Ensure backend root and venv site-packages are on sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_PACKAGES = os.path.join(BASE_DIR, "venv", "Lib", "site-packages")
if os.path.isdir(VENV_PACKAGES) and VENV_PACKAGES not in sys.path:
    sys.path.insert(0, VENV_PACKAGES)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.main import app  # noqa: E402, F401

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
