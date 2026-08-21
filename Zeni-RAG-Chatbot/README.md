# Zeni - Ollama RAG Chatbot

Zeni is a lightweight, high-performance, and fully private Retrieval-Augmented Generation (RAG) chatbot. It runs entirely on your local machine using **FastAPI** for the backend and **Ollama** for embeddings and large language models (LLMs).

---

## 🚀 Key Features

* **Strict Local Privacy:** All document parsing, vector indexing, similarity searching, and text generation happen locally on your device. No data is sent to external APIs.
* **Smart Recursive Text Chunking:** Unlike naive character-sliced chunkers, Zeni uses a recursive character splitter. It preserves the semantic structure of your documents by prioritizing splits at paragraphs (`\n\n`), newlines (`\n`), and spaces (` `).
* **Contextual Vector Retrieval:** During indexing, document metadata (such as the filename) is injected into the vector embeddings. This drastically improves retrieval relevance when querying specific documents.
* **Server-Sent Events (SSE):** Features real-time, token-by-token response streaming from local Ollama models.
* **RAG & Direct Chat Modes:** Switch between RAG mode (answers are grounded strictly in your uploaded documents) and Direct Chat mode (general conversation with your LLM).
* **Modern dark UI:** Sleek, responsive web interface built with vanilla HTML, CSS, and JavaScript.

---

## 🛠️ Technology Stack

* **Frontend:** HTML5, CSS3, JavaScript (Vanilla, SSE streaming)
* **Backend:** FastAPI, Uvicorn (Asynchronous Python framework)
* **LLM Engine:** Ollama (local server)
* **Default Embedding Model:** `nomic-embed-text`
* **Supported Document Formats:** PDF, TXT, MD, CSV, JSON

---

## 📋 Prerequisites

Ensure you have the following installed on your machine:
1. **Python 3.10+**
2. **Ollama** (Download from [ollama.com](https://ollama.com))

---

## ⚙️ Installation & Setup

### 1. Set Up Ollama
Start your local Ollama server and pull the required models:
```bash
# Pull the embedding model (Required for document RAG)
ollama pull nomic-embed-text

# Pull your preferred chat model (e.g., Llama 3.2)
ollama pull llama3.2
```

### 2. Clone and Prepare Environment
Navigate to your project directory and set up a Python virtual environment:
```bash
# Create a virtual environment
python3 -m venv venv

# Activate the virtual environment
source venv/bin/activate  # On Windows, use: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Run the Application
Start the FastAPI server:
```bash
python app.py
```
The application will start, and the web interface will be served at **[http://localhost:8000](http://localhost:8000)**.

---

## 💡 How to Use

1. **Direct Chat:** Select your chat model from the sidebar dropdown, type a message, and hit enter.
2. **Upload Documents:** Go to the "Documents" section in the sidebar, select a file (PDF, TXT, MD, etc.), and click **Upload**.
3. **Ask with RAG:** Toggle the chat mode to **RAG**. Zeni will retrieve relevant chunks from your uploaded documents, construct a context-rich prompt, and return a grounded, balanced answer.
