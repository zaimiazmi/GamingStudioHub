"""Solo Production Hub — Flask app factory."""
from flask import Flask, render_template

from .config import ensure_dirs


def create_app():
    ensure_dirs()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 ** 3  # local only: big videos for the Toolbox
    from .routes import arsenal, brain, capcut, cleanup, gallery, lab, notebook, projects, recall, scripts, search, system, toolbox, vocab
    for mod in (projects, scripts, notebook, capcut, lab, search, system, brain, arsenal, gallery, toolbox, recall, vocab, cleanup):
        app.register_blueprint(mod.bp)

    from . import aio_inbox
    aio_inbox.start()  # 📥 watches the AIO inbox folder while the Hub runs

    @app.get("/")
    def index():
        return render_template("index.html")

    return app
