#  AI-Powered Workplace Safety Monitoring System (V3.0)

[![Python](https://img.shields.io/badge/Python-3.10-blue?logo=python)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react)](https://react.dev/)
[![YOLOv11](https://img.shields.io/badge/AI-YOLOv11-yellow)](https://github.com/ultralytics/ultralytics)
[![Docker](https://img.shields.io/badge/Docker-Enabled-2496ED?logo=docker)](https://www.docker.com/)

An enterprise-grade, event-driven SaaS platform that transforms passive CCTV into proactive safety intelligence. This system detects PPE violations (Hard Hats, Vests) and Zone Intrusions in real-time, broadcasting alerts to a live dashboard with sub-second latency.

##  Live Demo

### Real-Time Analysis
![Live Detection](demo_preview1.gif)

### AI Reporting & Q&A
![Q&A Feature](demo_preview2.gif)
##  Key Features

*   **Real-Time Detection:** Uses **YOLOv11** (Custom Trained) to detect safety violations.
*   **Event-Driven Architecture:** **Redis Pub/Sub** & **WebSockets** ensure alerts appear instantly on all connected devices (Mobile/Desktop) without refreshing.
*   **Generative AI Analytics:** Integrated **Llama-3.3 (via Groq)** allowing users to ask questions like *"Show me the high severity alerts from last week"* and receive Natural Language answers + Charts.
*   **Multilingual Support:** Full UI and Data translation support for **English, Russian, and Uzbek**.
*   **Edge-Ready:** Decoupled `live_ingestor.py` service designed to run on edge devices (Raspberry Pi/Jetson) while the brain runs on the cloud.

##  Technical Architecture

The project follows a decoupled microservices pattern:

1.  **Ingestion Layer:** Python script captures video, resizes frames for bandwidth optimization, and POSTs to the API.
2.  **Backend (Brain):** **FastAPI** processes frames, manages Stateful Tracking (to prevent flickering alerts), and publishes events to Redis.
3.  **Broker:** **Redis** handles the message queue.
4.  **Frontend (UI):** **React.js** consumes the WebSocket stream and renders a responsive dashboard.

##  Tech Stack

*   **AI/ML:** Ultralytics YOLOv11, OpenCV, Groq API (LLM)
*   **Backend:** Python, FastAPI, SQLite, Pydantic
*   **Frontend:** React.js, Plotly.js (Charts)
*   **DevOps:** Docker, Docker Compose, Redis

##  Installation & Setup

### Option 1: Docker (Recommended)
```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/safety-monitoring-system.git

# 2. Add your API Keys
# Rename .env.example to .env in the backend folder and add your Groq/Telegram keys.

# 3. Run with Compose
docker-compose up --build

### Option 2: Local Hybrid (For Mac M1/M2 Performance)
To utilize Apple Silicon native speed for AI inference:
code
Bash
# Terminal 1: Infrastructure
docker run -d -p 6379:6379 --name safety_redis redis

# Terminal 2: Backend
cd safety_project_backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 3: Frontend
cd safety_project_frontend
npm install
npm start

# Terminal 4: Camera Source
cd safety_project_backend
python live_ingestor.py
