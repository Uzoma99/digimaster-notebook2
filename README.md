# DT1 2026: Enabling Technologies – Assignment 1
**LLM Text Completion System (Streamlit + Flask API + Docker + GCP)**

## 1. Project Overview & Account Information

This project implements a containerized Large Language Model (LLM) text completion system consisting of a **Streamlit frontend** and a **Flask backend proxy** connected to the **OpenRouter API**. Both services are containerized with Docker, hosted on Docker Hub, orchestrated via Docker Compose, and deployed on a Google Cloud Platform (GCP) Ubuntu Virtual Machine protected by strict firewall rules.

* **GitHub Username:** `<your-github-username>`
* **GitHub Repository:** `yuting_zhang-dt1-26` (Private, collaborator `sid027` added)
* **Docker Hub Username:** `uzoma99`
  * **Backend Image (Private):** `uzoma99/digimaster-api:latest`
  * **Frontend Image (Public):** `uzoma99/digimaster-frontend:latest`
* **GCP Deployment URL:** `http://<your-gcp-vm-external-ip>:8501` (Access restricted via GCP Firewall)

---

## 2. System Architecture & Data Flow

### Architecture Diagram

```mermaid
flowchart LR
    User["User Browser\n(Authorized IP / Sid's CIDR)"]
    FW["GCP VPC Firewall\n(TCP 8501 Only)"]

    subgraph VM["GCP Compute Engine VM (Ubuntu + Docker Compose)"]
        subgraph DockerNet["Docker Bridge Network"]
            FE["Frontend Container\nStreamlit (Port 8501)\nuzoma99/digimaster-frontend:latest"]
            API["Backend Container\nFlask Proxy (Port 5001)\nuzoma99/digimaster-api:latest"]
            ENV[".env File\nOPENROUTER_API_KEY\nBASE_URL=http://api:5001"]
        end
    end

    OR["OpenRouter API\n[https://openrouter.ai/api/v1](https://openrouter.ai/api/v1)"]

    User -->|"1. HTTP Prompt Request (Port 8501)"| FW
    FW -->|"2. Allowed Ingress Traffic"| FE
    ENV -.->|"Injected at Runtime"| FE
    ENV -.->|"Injected at Runtime"| API
    FE -->|"3. GET /chat?input=...&model_id=... (Internal DNS)"| API
    API -->|"4. HTTPS Chat Completion Request (OpenAI SDK)"| OR
    OR -->|"5. JSON LLM Response"| API
    API -->|"6. JSON {ack, model}"| FE
    FE -->|"7. Rendered Markdown Answer"| User
```

### Components & Interaction
1. **User Browser:** Interacts with the Streamlit web UI over HTTP on port `8501`.
2. **GCP VPC Firewall:** Restricts inbound traffic strictly to whitelisted source IP ranges (author's IP `/32` and Sid Singh's CIDR). Port `5001` does not need to be publicly exposed because the frontend communicates with the backend internally.
3. **Frontend Container (`frontend`):** Runs Streamlit on port `8501`. Collects user prompts, model selection, temperature, reasoning flag, and optional API key override, then sends HTTP requests to the backend via Docker's internal DNS (`http://api:5001`).
4. **Backend Container (`api`):** Runs a Flask proxy server on port `5001`. Exposes `/ping` for health checks and `/chat` to forward completion requests to OpenRouter using the official `openai` Python SDK.
5. **OpenRouter API:** External LLM gateway routing requests to the selected model (default: `nvidia/nemotron-3-ultra-550b-a55b:free`) and returning the generated text.

---

## 3. Repository Structure

```text
.
├── api.py                 # Flask backend proxy with /ping and /chat endpoints
├── frontend.py            # Streamlit chat UI with model selector & controls
├── Dockerfile.api         # Docker build file for the Flask API service
├── Dockerfile.frontend    # Docker build file for the Streamlit frontend service
├── compose.yaml           # Docker Compose orchestration for both services
├── .env_example           # Template for required environment variables
├── .gitignore             # Prevents .env and cache files from being pushed to GitHub
├── .dockerignore          # Prevents .env and local files from being baked into images
└── README.md              # System documentation
```

---

## 4. Key Diagnostics, Fixes & Improvements

As expected in the assignment, the starter codebase required diagnosis and several architectural, security, and usability fixes:

| Issue Identified | Root Cause | Solution Implemented |
| :--- | :--- | :--- |
| **API Key Leak Risk in Public Image** | `Dockerfile.frontend` copied `.env` directly into the image (`COPY ... .env /app/`), which would expose secrets in a public Docker Hub repo. | Removed `.env` from `Dockerfile.frontend`, added `.dockerignore`/`.gitignore`, and injected `.env` solely at runtime via `compose.yaml`. |
| **Heavy / Broken Alpine Build** | `Dockerfile.api` used `python:3.13-alpine` with a shared `Pipfile.lock` containing heavy frontend packages (`streamlit`, `pandas`, `pyarrow`), causing build failures and bloated images. | Switched both Dockerfiles to `python:3.13-slim` and installed only service-specific dependencies (`flask`, `openai` for API; `streamlit`, `requests` for frontend). Removed unused `git clone` of `streamlit-example`. |
| **Hardcoded Reasoning Parameter & Unhandled Errors** | `api.py` forced `extra_body={"reasoning": {"enabled": True}}` and lacked error handling, causing 500 crashes when free models hit rate limits (429) or didn't support reasoning. | Added parameter validation, `try/except` error handling returning clean JSON errors, optional `temperature` & `reasoning` controls, and support for both `GET` and `POST`. |
| **Container Networking (`localhost` vs DNS)** | Using `localhost:5001` inside the frontend container fails because each container has its own network namespace. | Configured `BASE_URL=http://api:5001` in `.env` so the frontend resolves the backend via Docker Compose's internal DNS. |
| **Frontend UX & Input Clearing** | Basic `st.text_input` did not clear after submission, had no chat history, and hardcoded a single model. | Upgraded to `st.chat_input` and `st.chat_message` (auto-clearing input with persistent history), added a free-model dropdown + custom model input, sidebar controls (`Temperature`, `Reasoning`, API key override, `Ping API`, `Clear Chat`), and latency display. |

---

## 5. API Endpoints (`api.py`)

* **`GET /ping`**
  * Health check endpoint.
  * **Response (`200 OK`):** `{"ack": "pong"}`
* **`GET` / `POST /chat`**
  * **Parameters:** `input` (required), `model_id` (required), `openrouter_token` (optional if set in `.env`), `temperature` (optional float), `reasoning` (optional boolean).
  * **Response (`200 OK`):** `{"ack": "<model_response>", "model": "<model_id>"}`
  * **Error Response (`400` / `500`):** `{"error": "<error_details>"}`

---

## 6. Local Build & Docker Hub Push

1. Create a local `.env` file based on `.env_example`:
   ```env
   OPENROUTER_API_KEY=your_openrouter_api_key
   BASE_URL=http://api:5001
   ```

2. Build both images for `linux/amd64` (compatible with GCP Compute Engine VMs):
   ```bash
   docker build --platform linux/amd64 -f Dockerfile.api -t uzoma99/digimaster-api:latest .
   docker build --platform linux/amd64 -f Dockerfile.frontend -t uzoma99/digimaster-frontend:latest .
   ```

3. Test locally:
   ```bash
   docker compose up -d
   curl http://localhost:5001/ping
   # Open http://localhost:8501 in browser
   ```

4. Push to Docker Hub (`digimaster-api` set to **Private**, `digimaster-frontend` set to **Public**):
   ```bash
   docker login -u uzoma99
   docker push uzoma99/digimaster-api:latest
   docker push uzoma99/digimaster-frontend:latest
   ```

---

## 7. Deployment on Google Cloud Platform (GCP)

1. **Provision VM:** Created an Ubuntu VM instance on GCP Compute Engine.
2. **Install Docker & Compose:** Installed Docker Engine and the Docker Compose plugin via SSH.
3. **Configure Deployment Directory:** Created `~/dt1-app` containing `compose.yaml` and `.env` (with the OpenRouter API key and `BASE_URL=http://api:5001`).
4. **Pull & Start Containers:**
   ```bash
   docker login -u uzoma99
   docker compose pull
   docker compose up -d
   docker compose ps
   ```
5. **Firewall Configuration:**
   * Created an Ingress VPC Firewall rule allowing **TCP port `8501`** only from authorized source IPv4 CIDR blocks (my IP `/32` and Sid Singh's CIDR).
   * Denied public access (`0.0.0.0/0` is **not** used) and kept backend port `5001` isolated from external access.

---

## 8. Shortcomings & Future Improvements

While the system meets all functional and deployment requirements, several limitations exist in a production context:

1. **Unencrypted HTTP Traffic:** The frontend is served over plain HTTP (`:8501`). Adding a reverse proxy (e.g., Nginx or Caddy) with TLS/HTTPS certificates (Let's Encrypt) would encrypt traffic in transit.
2. **Sensitive Data in Query Parameters:** Passing `openrouter_token` via `GET` query parameters can expose credentials in server/proxy logs. Migrating the frontend call to `POST` with JSON payloads and HTTP Authorization headers (or keeping the key strictly server-side in `api.py`) would significantly improve security.
3. **Flask Development Server:** `api.py` runs Flask's built-in server. A production WSGI server such as **Gunicorn** with multiple workers should be used to handle concurrent requests reliably.
4. **Stateless Single-Turn Context:** Although the frontend displays chat history, each API request only sends the latest prompt to OpenRouter. Passing the full message history array would enable true multi-turn conversational memory.
5. **Free-Tier Rate Limits & Availability:** Free OpenRouter models are subject to strict rate limits and occasional downtime. Implementing retry/backoff logic or automatic fallback to secondary models would improve resilience.
6. **IP-Based Access Control Only:** Relying solely on firewall CIDR rules breaks when users switch networks (dynamic IPs). Adding application-level authentication (e.g., OAuth2 or Identity-Aware Proxy) would provide more flexible and robust access control.
