import os
import json
import uuid
import requests
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

# Import our custom modules
from vector_store import VectorStore
from document_processor import extract_text_from_file, chunk_text

# Initialize directories
DATA_DIR = "data"
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Initialize vector store
vector_store = VectorStore(storage_path=os.path.join(DATA_DIR, "vector_store.json"))

app = FastAPI(title="Zeni - Ollama RAG Chatbot")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = "http://localhost:11434"

# Models
class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    temperature: Optional[float] = 0.7

class RAGChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    top_k: Optional[int] = 3
    temperature: Optional[float] = 0.7
    doc_id: Optional[str] = None


def get_embedding(text: str) -> List[float]:
    """Generates embeddings using local Ollama nomic-embed-text model."""
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": "nomic-embed-text", "prompt": text},
            timeout=10
        )
        if response.status_code != 200:
            raise HTTPException(
                status_code=500,
                detail=f"Ollama embedding failed with code {response.status_code}: {response.text}"
            )
        return response.json()["embedding"]
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to connect to Ollama server at {OLLAMA_URL}. Ensure Ollama is running. Error: {e}"
        )


@app.get("/api/models")
async def get_models():
    """Fetches list of available models on local Ollama server."""
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if response.status_code != 200:
            return {"models": []}
        
        data = response.json()
        models = []
        for model in data.get("models", []):
            name = model.get("name")
            # Exclude embedding models from chat models dropdown
            if "embed" not in name:
                models.append({
                    "name": name,
                    "details": model.get("details", {})
                })
        return {"models": models}
    except Exception as e:
        return {"models": [], "error": str(e), "message": "Ensure Ollama is running locally ('ollama serve')"}


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    chunk_size: int = Form(800),
    chunk_overlap: int = Form(150)
):
    """Uploads a document, extracts text, chunks it, embeds it, and stores in the vector store."""
    try:
        file_id = str(uuid.uuid4())
        safe_filename = "".join([c if c.isalnum() or c in "._-" else "_" for c in file.filename])
        file_path = os.path.join(UPLOAD_DIR, f"{file_id}_{safe_filename}")
        
        # Save file to uploads directory
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
            
        # Extract raw text
        text = extract_text_from_file(file_path)
        if not text.strip():
            raise HTTPException(status_code=400, detail="The uploaded file contains no readable text.")
            
        # Chunk text
        chunks = chunk_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        if not chunks:
            raise HTTPException(status_code=400, detail="Text was too short or could not be chunked.")
            
        # Generate embeddings for each chunk with document context
        embeddings = []
        for chunk in chunks:
            contextualized_text = f"Document: {file.filename}\n{chunk}"
            emb = get_embedding(contextualized_text)
            embeddings.append(emb)
            
        # Add to vector store
        vector_store.add_chunks(
            doc_id=file_id,
            doc_name=file.filename,
            text_chunks=chunks,
            embeddings=embeddings
        )
        
        # We can delete the raw file now or keep it. Let's keep it in the upload folder
        return {
            "status": "success",
            "doc_id": file_id,
            "doc_name": file.filename,
            "chunks_count": len(chunks)
        }
        
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


@app.get("/api/documents")
async def get_documents():
    """Lists metadata for all uploaded documents."""
    return {"documents": vector_store.get_all_documents()}


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str):
    """Deletes a document from the vector store."""
    vector_store.delete_document(doc_id)
    return {"status": "success", "message": f"Document {doc_id} deleted."}


@app.post("/api/chat")
async def chat_direct(request: ChatRequest):
    """Directly streams assistant chat from local Ollama without RAG context."""
    
    # Convert Pydantic request to Ollama format
    payload = {
        "model": request.model,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "options": {
            "temperature": request.temperature
        },
        "stream": True
    }
    
    def generate_chat_stream():
        try:
            resp = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, stream=True)
            if resp.status_code != 200:
                yield f"data: {json.dumps({'error': f'Ollama error: {resp.text}'})}\n\n"
                return
                
            for line in resp.iter_lines():
                if line:
                    decoded = line.decode('utf-8')
                    data = json.loads(decoded)
                    message_chunk = data.get("message", {}).get("content", "")
                    done = data.get("done", False)
                    
                    yield f"data: {json.dumps({'content': message_chunk, 'done': done})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': f'Failed to stream from Ollama: {str(e)}'})}\n\n"
            
    return StreamingResponse(generate_chat_stream(), media_type="text/event-stream")


@app.post("/api/chat/rag")
async def chat_rag(request: RAGChatRequest):
    """RAG-augmented assistant chat: retrieves context, builds prompt, and streams response."""
    
    if not request.messages:
        raise HTTPException(status_code=400, detail="Messages list cannot be empty.")
        
    # Get the last user message
    user_query = request.messages[-1].content
    
    # Embed the query
    query_emb = get_embedding(user_query)
    
    # Search top-K similar chunks (filtered by doc_id if provided)
    search_results = vector_store.similarity_search(query_emb, top_k=request.top_k, doc_id=request.doc_id)
    
    # Compile sources and context
    sources = []
    context_text = ""
    
    for idx, res in enumerate(search_results):
        chunk = res["chunk"]
        score = res["score"]
        sources.append({
            "doc_name": chunk["doc_name"],
            "score": score,
            "text": chunk["text"]
        })
        context_text += f"Source [{idx + 1}] - File: {chunk['doc_name']}\n{chunk['text']}\n\n"
        
    # Build augmented user prompt
    if context_text:
        augmented_prompt = (
            f"You are a strict QA assistant. Answer the user's question using ONLY the context provided below. "
            f"If the answer cannot be found in the context, or if the context is not relevant, simply reply: "
            f"\"Information not found in the uploaded files.Please , ask questin related to the particular file.qqq\" Do NOT use your general knowledge, and do not make up facts. "
            f"Provide a balanced answer: cover the essential details from the context to be informative, but be concise enough to avoid unnecessary wordiness or repetition.\n\n"
            f"--- CONTEXT ---\n{context_text.strip()}\n-----------------\n\n"
            f"Question: {user_query}"
        )
    else:
        augmented_prompt = (
            f"You are a strict QA assistant. Answer the user's question. Since no context or documents are provided, "
            f"you must reply: \"Information not found in the uploaded files. Please , ask questin related to the particular file.\"\n\n"
            f"Question: {user_query}"
        )
        
    # Reconstruct messages list for Ollama, replacing the last user query with the augmented one
    ollama_messages = []
    for m in request.messages[:-1]:
        ollama_messages.append({"role": m.role, "content": m.content})
        
    ollama_messages.append({"role": "user", "content": augmented_prompt})
    
    payload = {
        "model": request.model,
        "messages": ollama_messages,
        "options": {
            "temperature": request.temperature
        },
        "stream": True
    }
    
    def generate_rag_stream():
        try:
            # 1. Send retrieved sources FIRST so UI can render them
            yield f"data: {json.dumps({'sources': sources})}\n\n"
            
            # 2. Call Ollama and stream the actual content
            resp = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, stream=True)
            if resp.status_code != 200:
                yield f"data: {json.dumps({'error': f'Ollama error: {resp.text}'})}\n\n"
                return
                
            for line in resp.iter_lines():
                if line:
                    decoded = line.decode('utf-8')
                    data = json.loads(decoded)
                    message_chunk = data.get("message", {}).get("content", "")
                    done = data.get("done", False)
                    
                    yield f"data: {json.dumps({'content': message_chunk, 'done': done})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': f'Failed to stream RAG response: {str(e)}'})}\n\n"
            
    return StreamingResponse(generate_rag_stream(), media_type="text/event-stream")


# Mount static folder for frontend files at the root
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
