import os
from flask import Flask
from threading import Thread
import logging

# Disable flask logging to keep terminal clean
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

app = Flask(__name__)

@app.route('/')
def home():
    return "Pornhwa Zone Bot is Alive and Running 24/7!"

@app.route('/health')
def health():
    return "OK", 200

def run():
    # Render provides PORT via environment variable; fallback to 7860 for HF Spaces
    port = int(os.environ.get("PORT", 7860))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run)
    t.start()
