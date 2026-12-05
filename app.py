"""Flask app for the medicine-label easy explanation helper."""
import logging

from flask import Flask, jsonify, render_template, request

from analyzer import AnalyzeError, analyze_text

MAX_INPUT_CHARS = 5000

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)


def error_response(message, status):
    return jsonify({"medicines": [], "unreadable": True, "message": message}), status


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/analyze")
def analyze():
    body = request.get_json(silent=True) or {}
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return error_response("약 봉지에 적힌 글자를 입력해 주세요.", 400)
    if len(text) > MAX_INPUT_CHARS:
        return error_response(f"글이 너무 깁니다. {MAX_INPUT_CHARS}자 이하로 입력해 주세요.", 400)

    try:
        return jsonify(analyze_text(text.strip()))
    except AnalyzeError as exc:
        return error_response(str(exc), 502)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
