import os
import time
import requests
import streamlit as st

st.set_page_config(page_title="DT1 LLM Chat System", page_icon="🤖", layout="centered")
st.title("DT1 Text Completion System")
st.caption("Streamlit Frontend → Flask API Proxy (Docker) → OpenRouter")

DEFAULT_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
    "mistralai/mistral-small-3.1-24b-instruct:free",
    "Custom model...",
]

if "host" not in st.session_state:
    st.session_state.host = os.getenv("BASE_URL", "http://api:5001").rstrip("/")
if "default_api_token" not in st.session_state:
    st.session_state.default_api_token = os.getenv("OPENROUTER_API_KEY", "")
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Settings")

    selected_option = st.selectbox("Model", DEFAULT_MODELS, index=0)
    if selected_option == "Custom model...":
        model_id = st.text_input("Enter OpenRouter Model ID", value="nvidia/nemotron-3-ultra-550b-a55b:free")
    else:
        model_id = selected_option

    custom_key = st.text_input(
        "OpenRouter API Key (optional override)",
        type="password",
        help="Leave blank to use OPENROUTER_API_KEY from server .env",
    )
    active_token = custom_key.strip() or st.session_state.default_api_token

    temperature = st.slider("Temperature", min_value=0.0, max_value=2.0, value=0.7, step=0.1)
    enable_reasoning = st.checkbox("Enable Reasoning", value=False)

    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Ping API", use_container_width=True):
            try:
                r = requests.get(f"{st.session_state.host}/ping", timeout=5)
                if r.status_code == 200 and r.json().get("ack") == "pong":
                    st.success("API Online (pong)")
                else:
                    st.error(f"Unexpected: {r.status_code}")
            except requests.exceptions.RequestException as e:
                st.error(f"Unreachable: {e}")

    with col2:
        if st.button("Clear Chat", use_container_width=True):
            st.session_state.messages = []
            st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("meta"):
            st.caption(msg["meta"])

if user_input := st.chat_input("Ask me something (e.g., hello)..."):
    if not active_token:
        st.error("OpenRouter API Key is missing. Set it in .env or enter it in the sidebar.")
    else:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner(f"Calling {model_id}..."):
                start_time = time.time()
                try:
                    response = requests.get(
                        f"{st.session_state.host}/chat",
                        params={
                            "model_id": model_id,
                            "openrouter_token": active_token,
                            "input": user_input,
                            "temperature": temperature,
                            "reasoning": str(enable_reasoning).lower(),
                        },
                        timeout=120,
                    )
                    elapsed = time.time() - start_time

                    if response.status_code == 200:
                        answer = response.json().get("ack", "")
                        meta = f"Model: `{model_id}` | Latency: {elapsed:.2f}s"
                        st.markdown(answer)
                        st.caption(meta)
                        st.session_state.messages.append(
                            {"role": "assistant", "content": answer, "meta": meta}
                        )
                    else:
                        try:
                            err_msg = response.json().get("error", response.text)
                        except ValueError:
                            err_msg = response.text
                        st.error(f"API Error ({response.status_code}): {err_msg}")
                except requests.exceptions.RequestException as e:
                    st.error(f"Connection failed: {e}")