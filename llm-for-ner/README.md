# LogNER & RAG Intelligence System

A security audit log parser, Named Entity Recognition (NER), and Retrieval-Augmented Generation (RAG) analytics system. It allows security analysts to upload raw server or cloud audit logs, automatically extract key security entities using local LLMs (Ollama) or cloud models (Groq), embed log entries for semantic similarity search, and chat with an AI agent to query and analyze log data using natural language.

---

## 🚀 Key Features

*   **Multi-Format Log Parsing**: Automatically parses standard JSON, JSON Lines (`.jsonl`), or raw text log files (falls back to regex-based timestamp and log-level extraction).
*   **AI-Powered Named Entity Recognition (NER)**: Extracts crucial security entities including IP Addresses, Resource IDs, Resource Names, Operations, User Principals, Timestamps, Location, VM SKUs, Severity, Status, and automatically generates:
    *   *Natural English Summaries* of user operations.
    *   *Suspicious Pattern Detection* (e.g., latency issues, unexpected locations).
*   **Hybrid Entity Extraction**: Combines advanced LLM prompts with a deterministic programmatic rule parser as a bulletproof fallback.
*   **Caching & Optimization**: Implements local JSON cache to prevent redundant API calls for duplicate log lines, ensuring lightning-fast uploads and analyses.
*   **Custom Vector Database**: Includes a lightweight, pure-Python JSON-based vector store implementing Cosine Similarity, removing heavy external database dependencies.
*   **Conversational RAG Chat Agent**: A streaming-enabled chatbot allowing security experts to interrogate their logs using local Ollama models (e.g., `llama3.2`) or Groq APIs (e.g., Llama 3.1).
*   **Intuitive Analytics UI Dashboard**:
    *   **Metrics & Insights**: Visualizes total logs, success rates, unique active users, and system anomalies.
    *   **NER Explorer**: Search, filter, and page through extracted entities in an interactive grid.
    *   **RAG Agent**: Interactive workspace to query logs and receive answers citing relevant log metadata.
    *   **Upload Portal**: Simple drag-and-drop log file uploader.

---

## 🛠️ Tech Stack

### Backend
*   **FastAPI**: Modern, high-performance web framework for Python.
*   **Pydantic**: Data validation and setting management.
*   **Uvicorn**: Lightning-fast ASGI server implementation.
*   **Requests**: HTTP client for communicating with Ollama and Groq APIs.

### Frontend
*   **HTML5 / Vanilla CSS3**: Sleek dark-mode aesthetic with custom animations and glassmorphism cards.
*   **Vanilla JS**: Dynamic client-side operations, SSE (Server-Sent Events) chat streaming, and DOM updates.
*   **Chart.js**: Interactive visualization charts for severity breakdowns and action timelines.
*   **Lucide Icons**: Clean, consistent vector iconography.

### AI Engine & Embeddings
*   **Ollama** (Local): Runs model execution locally (default: `llama3.2` and `nomic-embed-text` for vectors).
*   **Groq API** (Cloud): Ultra-fast inference API support for larger models (Llama 3.1/Mixtral/Gemma2).

---

## 📁 Project Structure

```text
├── app.py              # FastAPI server, endpoints, anomalous detection, and chat server
├── parser.py           # Multi-format log reader (JSON, JSONL, raw text fallback)
├── ner.py              # Entity extraction client (Groq / Ollama / programmatic fallback)
├── vector_store.py     # Local JSON-based vector store & cosine similarity implementation
├── run.sh              # Unix startup shell script
├── .gitignore          # Git exclusion rules
├── .env                # Environment secrets (e.g., GROQ_API_KEY)
├── data/
│   ├── uploads/        # Directory where uploaded files are stored
│   ├── logs_db.json    # Metadata and combined entities database
│   ├── ner_cache.json  # LLM response cache for log records
│   └── vector_store.json  # Cached document vectors and text embeddings
└── static/             # Single Page Application assets
    ├── index.html      # Main user interface layout
    ├── css/
    │   └── style.css   # Custom styling (glassmorphism dashboard)
    └── js/
        └── app.js      # App controller logic, REST API calls, and charts management
```

---

## ⚙️ Installation & Setup

### 1. Prerequisites
Ensure you have **Python 3.11+** installed on your system.

### 2. Install Python Dependencies
Install the required packages using `pip`:
```bash
pip install fastapi uvicorn requests python-multipart pydantic
```

### 3. Install & Setup Ollama (For Local Running)
To use local embeddings and models:
1. Download and install [Ollama](https://ollama.com/).
2. Start the Ollama service.
3. Pull the required models:
   ```bash
   # Pull text embedding model
   ollama pull nomic-embed-text
   
   # Pull default local LLM
   ollama pull llama3.2
   ```

### 4. Configure Groq API (Optional)
If you wish to use high-speed cloud models:
1. Obtain an API key from [Groq Console](https://console.groq.com/).
2. Create a `.env` file in the root directory:
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```

---

## 🏃 Running the Application

1. Make the startup script executable:
   ```bash
   chmod +x run.sh
   ```
2. Start the server:
   ```bash
   ./run.sh
   ```
   *Alternatively, run direct via python:*
   ```bash
   python app.py
   ```
3. Open your browser and navigate to:
   [http://localhost:8000](http://localhost:8000)

---

## 🛡️ API Endpoints Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| **GET** | `/api/models` | Lists available local Ollama models and cloud Groq models. |
| **POST** | `/api/upload` | Uploads a log file, extracts entities, generates embeddings, and indexes it. |
| **GET** | `/api/documents` | Returns metadata of all parsed log files. |
| **POST** | `/api/chat` | Streaming endpoint (`text/event-stream`) for conversational RAG queries. |
