"""Solo Production Hub — Flask app factory."""
from flask import Flask, render_template

from .config import ensure_dirs


def create_app():
    ensure_dirs()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
    from .routes import arsenal, brain, capcut, gallery, lab, notebook, projects, scripts, search, system
    for mod in (projects, scripts, notebook, capcut, lab, search, system, brain, arsenal, gallery):
        app.register_blueprint(mod.bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    return app
