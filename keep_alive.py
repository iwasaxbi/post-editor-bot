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

def run():
    # Hugging Face Spaces always expose port 7860
    app.run(host='0.0.0.0', port=7860)

def keep_alive():
    t = Thread(target=run)
    t.start()