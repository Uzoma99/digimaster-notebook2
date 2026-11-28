from flask import Flask, request as req, jsonify
from openai import OpenAI
import logging
import os

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)


def query(prompt, model_id, api_token, temperature=None, enable_reasoning=False):
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_token,
    )

    kwargs = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
    }
    if temperature is not None:
        kwargs["temperature"] = temperature
    if enable_reasoning:
        kwargs["extra_body"] = {"reasoning": {"enabled": True}}

    return client.chat.completions.create(**kwargs)


@app.route("/chat", methods=["GET", "POST"])
def call_openrouter_chat_model():
    if req.method == "POST":
        body = req.get_json(silent=True) or {}
        model_id = body.get("model_id")
        openrouter_token = body.get("openrouter_token") or os.getenv("OPENROUTER_API_KEY")
        questions = body.get("input")
        temperature = body.get("temperature")
        enable_reasoning = bool(body.get("reasoning", False))
    else:
        model_id = req.args.get("model_id")
        openrouter_token = req.args.get("openrouter_token") or os.getenv("OPENROUTER_API_KEY")
        questions = req.args.get("input")
        temperature = req.args.get("temperature", type=float)
        enable_reasoning = req.args.get("reasoning", "false").lower() == "true"

    if not questions:
        res = jsonify({"error": "Missing 'input' prompt."})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 400
    if not model_id:
        res = jsonify({"error": "Missing 'model_id'."})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 400
    if not openrouter_token:
        res = jsonify({"error": "Missing 'openrouter_token'."})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 400

    try:
        logging.info(f"Calling OpenRouter model: {model_id}")
        data = query(
            prompt=str(questions),
            model_id=model_id,
            api_token=openrouter_token,
            temperature=temperature,
            enable_reasoning=enable_reasoning,
        )
        reply = data.choices[0].message.content
        output = jsonify({"ack": reply, "model": model_id})
        output.headers.add("Access-Control-Allow-Origin", "*")
        return output, 200
    except Exception as e:
        logging.exception("OpenRouter API call failed")
        output = jsonify({"error": str(e)})
        output.headers.add("Access-Control-Allow-Origin", "*")
        return output, 500


@app.route("/ping", methods=["GET"])
def ping():
    output = jsonify({"ack": "pong"})
    output.headers.add("Access-Control-Allow-Origin", "*")
    return output, 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(debug=False, host="0.0.0.0", port=port)