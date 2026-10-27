"""Entry point: cd backend && uv run uvicorn app.main:app --reload --port 8000"""

import logging

from dotenv import load_dotenv

from app import config
from app.application import create_app

load_dotenv(config.BACKEND_DIR.parent / ".env")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s : %(message)s")

app = create_app()
