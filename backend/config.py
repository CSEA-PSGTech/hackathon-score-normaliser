"""Backend configuration, loaded from environment (.env)."""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")

    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB = os.getenv("MONGO_DB", "score_normalizer")
    MONGO_RESULTS_COLLECTION = os.getenv("MONGO_RESULTS_COLLECTION", "results")

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
    CONFIG_FILE = os.getenv("CONFIG_FILE", os.path.join(os.path.dirname(__file__), "config.json"))

    # CORS: comma-separated allowed origins, or "*" for any
    FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
    TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", "12"))

    PORT = int(os.getenv("PORT", "5055"))
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"
