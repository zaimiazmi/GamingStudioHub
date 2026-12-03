import os

from . import create_app

if __name__ == "__main__":
    port = int(os.environ.get("HUB_PORT", 5050))
    create_app().run(host="127.0.0.1", port=port, debug=False, threaded=True)
