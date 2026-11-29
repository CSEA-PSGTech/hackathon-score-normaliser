"""Application factory — JSON API with CORS."""
from flask import Flask
from flask_cors import CORS
from config import Config
from .store import init_store
from .api import api


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.secret_key = app.config["SECRET_KEY"]

    origins = app.config["FRONTEND_ORIGIN"]
    origins = "*" if origins.strip() == "*" else [o.strip() for o in origins.split(",") if o.strip()]
    CORS(app, resources={r"/api/*": {"origins": origins}}, expose_headers=["Content-Disposition"])

    init_store(app.config["MONGO_URI"], app.config["MONGO_DB"], app.config["MONGO_RESULTS_COLLECTION"])
    app.register_blueprint(api)
    return app
