from flask import Flask, send_from_directory, jsonify
import os
app = Flask(__name__, static_folder="static")
@app.get("/")
def home(): return send_from_directory("static", "index.html")
@app.get("/health")
def health(): return jsonify(status="ok")
if __name__ == "__main__": app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)))
