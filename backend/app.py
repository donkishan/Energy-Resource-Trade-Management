import os
import json
import traceback
import requests
from flask import Flask, request, jsonify, make_response, Response, stream_with_context
from flask_cors import CORS
from flask_wtf.csrf import generate_csrf, CSRFProtect
from extensions import mysql, login_manager, csrf
from auth import auth

# ✅ Gemini Config (if needed, remove if not using it)
import google.generativeai as genai
GEMINI_API_KEY = "AIzaSyC9R3DZJqma0R2ofjcrlxarelkcUnAK33c"
genai.configure(api_key=GEMINI_API_KEY)

app = Flask(__name__)
app.secret_key = "dev_secret_key"
app.config['SECRET_KEY'] = app.secret_key

# ✅ MySQL Setup (keep if used elsewhere)
app.config.update(
    MYSQL_HOST='localhost',
    MYSQL_USER='root',
    MYSQL_PASSWORD='kishan21',
    MYSQL_DB='react_flask_auth',
    MYSQL_CURSORCLASS='DictCursor',
    SESSION_COOKIE_NAME='session',
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    SESSION_COOKIE_HTTPONLY=True,
)

# ✅ Init Extensions
CORS(app, supports_credentials=True, origins=["http://localhost:3000"])
csrf.init_app(app)
mysql.init_app(app)
login_manager.init_app(app)
app.register_blueprint(auth)

# ✅ CSRF Token Route
@app.route("/csrf-token", methods=["GET"])
def get_csrf_token():
    token = generate_csrf()
    response = make_response(jsonify({'csrf_token': token}))
    response.set_cookie("csrf_token", token, samesite="Lax")
    return response

# ✅ Security Headers
@app.after_request
def apply_security_headers(response):
    response.headers.update({
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self' http://127.0.0.1:5000; frame-ancestors 'none';",
        "X-XSS-Protection": "1; mode=block",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer"
    })
    return response

# ✅ AI Chat Route using local JSON
# ✅ AI Chat Route using only users.json
@app.route("/chat", methods=["POST"])
@csrf.exempt
def chat():
    try:
        data = request.get_json()
        question = data.get("question", "").strip()
        if not question:
            return jsonify({"error": "Please provide a question."}), 400

        # ✅ Load only users.json
        users_path = os.path.join(os.path.dirname(__file__), 'data', 'users.json')
        if not os.path.exists(users_path):
            return jsonify({"error": "users.json not found"}), 404

        with open(users_path, 'r', encoding='utf-8') as f:
            users = json.load(f)

        # ✅ Build the prompt with a preview of the first few records
        preview_users = json.dumps(users[:2], indent=2)

        prompt = f"""
You are an AI assistant. You are given a user table with the following records:

{preview_users}

Answer the user's question based on this user data.

User's question: {question}
        """

        # ✅ Call Ollama (Mistral)
        resp = requests.post("http://localhost:11434/api/generate", json={
            "model": "mistral",
            "prompt": prompt,
            "stream": False
        })

        if resp.status_code != 200:
            return jsonify({"error": "Model API error"}), 500

        response_text = resp.json().get("response", "").strip()

        # ✅ Stream output word-by-word
        def stream_result():
            for word in response_text.split():
                yield word + " "

        return Response(stream_with_context(stream_result()), mimetype="text/plain")

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"Execution error: {str(e)}"}), 500



# ✅ Run Server
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)