import os
import json
import uuid
import datetime
import requests
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

# Import custom modules
from parser import parse_log_file
from vector_store import VectorStore
from ner import LogNER

# Initialize directories
DATA_DIR = "data"
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Initialize modules
vector_store = VectorStore(storage_path=os.path.join(DATA_DIR, "vector_store.json"))
ner_processor = LogNER(model_name="llama3.2")

app = FastAPI(title="LogNER & RAG Analytics System")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = "http://localhost:11434"
LOGS_DB_PATH = os.path.join(DATA_DIR, "logs_db.json")

# Data Models
class ChatMessage(BaseModel):
    role: str
    content: str

class RAGChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    top_k: Optional[int] = 5
    temperature: Optional[float] = 0.2
    doc_id: Optional[str] = None

# Database helper functions
def load_logs_db() -> dict:
    if os.path.exists(LOGS_DB_PATH):
        try:
            with open(LOGS_DB_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_logs_db(data: dict):
    try:
        with open(LOGS_DB_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving logs database: {e}")

def get_embedding(text: str) -> List[float]:
    # call local ollama to get embeddings
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": "nomic-embed-text", "prompt": text},
            timeout=15
        )
        if response.status_code != 200:
            raise HTTPException(
                status_code=500,
                detail=f"Ollama embedding failed: {response.text}"
            )
        return response.json()["embedding"]
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Ollama connection error. Is it running? Error: {e}"
        )

# load default mentor logs if db is empty
def auto_import_mentor_logs():
    db = load_logs_db()
    if not db:
        mentor_logs_path = os.path.join(DATA_DIR, "mentor_logs.json")
        if os.path.exists(mentor_logs_path):
            print("Auto-importing default logs...")
            try:
                records = parse_log_file(mentor_logs_path)
                doc_id = "mentor-logs-default"
                doc_name = "mentor_logs.json"
                
                # check which model to use
                model_to_use = "llama3.2"
                try:
                    res = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
                    if res.status_code == 200:
                        available_models = [m["name"] for m in res.json().get("models", [])]
                        if "llama3.2:latest" in available_models:
                            model_to_use = "llama3.2:latest"
                        elif "qwen2.5-coder:7b" in available_models:
                            model_to_use = "qwen2.5-coder:7b"
                except Exception:
                    pass
                
                # process logs with AI
                extracted_entities = ner_processor.extract_entities_batch(records, model_name=model_to_use)
                
                # embed and store
                embeddings = []
                for rec in records:
                    serialized_text = vector_store._serialize_record_to_text(rec)
                    embeddings.append(get_embedding(serialized_text))
                    
                vector_store.add_records(doc_id, doc_name, records, embeddings)
                
                combined_records = []
                for i, (rec, ent) in enumerate(zip(records, extracted_entities)):
                    combined_records.append({
                        "id": f"{doc_id}_{i}",
                        "raw_record": rec,
                        "entities": ent
                    })
                    
                db[doc_id] = {
                    "doc_id": doc_id,
                    "doc_name": doc_name,
                    "upload_time": datetime.datetime.now().isoformat(),
                    "records": combined_records
                }
                save_logs_db(db)
                print("Default logs imported!")
            except Exception as e:
                print(f"Failed to auto-import logs: {e}")

@app.on_event("startup")
async def startup_event():
    auto_import_mentor_logs()

def load_groq_key() -> str:
    # loads groq api key

    key = os.environ.get("GROQ_API_KEY")
    if key:
        return key
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        if k.strip() == "GROQ_API_KEY":
                            return v.strip().strip('"').strip("'")
        except Exception:
            pass
    return ""

@app.get("/api/models")
async def get_models():
    # returns list of groq and local models
    models = []
    
    # load groq key
    groq_key = load_groq_key()
    if groq_key and groq_key != "your_groq_api_key_here":
        models.extend([
            {"name": "llama-3.1-8b-instant (Groq)", "details": {"parameter_size": "8B", "family": "Llama3.1"}},
            {"name": "mixtral-8x7b-32768 (Groq)", "details": {"parameter_size": "MoE", "family": "Mixtral"}},
            {"name": "gemma2-9b-it (Groq)", "details": {"parameter_size": "9B", "family": "Gemma2"}},
            {"name": "llama-3.1-70b-versatile (Groq)", "details": {"parameter_size": "70B", "family": "Llama3.1"}}
        ])
        
    # load ollama tags
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            data = response.json()
            for model in data.get("models", []):
                name = model.get("name")
                if "embed" not in name:
                    models.append({
                        "name": name,
                        "details": model.get("details", {})
                    })
    except Exception as e:
        print(f"Ollama tags fetch failed: {e}")
        
    return {"models": models}

@app.post("/api/upload")
async def upload_log_file(file: UploadFile = File(...), model: str = Form("llama3.2")):
    # route to upload log file, parse, ner, embed and store it
    try:
        doc_id = str(uuid.uuid4())
        safe_filename = "".join([c if c.isalnum() or c in "._-" else "_" for c in file.filename])
        file_path = os.path.join(UPLOAD_DIR, f"{doc_id}_{safe_filename}")
        
        # save file
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
            
        # parse
        try:
            records = parse_log_file(file_path)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to parse log file: {str(e)}")
            
        if not records:
            raise HTTPException(status_code=400, detail="The log file contains no readable log records.")
            
        # call entity extraction
        print(f"Extracting entities for {len(records)} records using {model}...")
        extracted_entities = ner_processor.extract_entities_batch(records, model_name=model)
        
        # get embeddings
        print(f"Generating embeddings for {len(records)} records...")
        embeddings = []
        for rec in records:
            serialized_text = vector_store._serialize_record_to_text(rec)
            embeddings.append(get_embedding(serialized_text))
            
        # save to vector database
        vector_store.add_records(doc_id, file.filename, records, embeddings)
        
        # save meta info in json db
        db = load_logs_db()
        combined_records = []
        for i, (rec, ent) in enumerate(zip(records, extracted_entities)):
            combined_records.append({
                "id": f"{doc_id}_{i}",
                "raw_record": rec,
                "entities": ent
            })
            
        db[doc_id] = {
            "doc_id": doc_id,
            "doc_name": file.filename,
            "upload_time": datetime.datetime.now().isoformat(),
            "records": combined_records
        }
        save_logs_db(db)
        
        return {
            "status": "success",
            "doc_id": doc_id,
            "doc_name": file.filename,
            "record_count": len(records)
        }
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

@app.get("/api/documents")
async def get_documents():
    # returns list of docs from db

    db = load_logs_db()
    docs = []
    for doc_id, data in db.items():
        docs.append({
            "doc_id": doc_id,
            "doc_name": data["doc_name"],
            "upload_time": data["upload_time"],
            "record_count": len(data["records"])
        })
    return {"documents": docs}

# detector function to compare log records and flag rare fields or high duration
def detect_anomalies(records: list) -> dict:
    if not records:
        return {"logs_with_anomalies": [], "global_insights": []}
        
    total_logs = len(records)
    ip_counts = {}
    op_counts = {}
    key_counts = {}
    
    # count frequency of key elements
    for r in records:
        raw_rec = r.get("raw_record", {})
        entities = r.get("entities", {})
        
        ip = entities.get("ip_address")
        if ip and ip != "N/A":
            ip_counts[ip] = ip_counts.get(ip, 0) + 1
            
        op = entities.get("operation")
        if op and op != "N/A":
            op_counts[op] = op_counts.get(op, 0) + 1
            
        if isinstance(raw_rec, dict):
            for k in raw_rec.keys():
                key_counts[k] = key_counts.get(k, 0) + 1
                
    logs_with_anomalies = []
    global_insights = []
    
    for r in records:
        rec_anomalies = []
        raw_rec = r.get("raw_record", {})
        entities = r.get("entities", {})
        rec_id = r.get("id")
        
        # 1. rare IP check
        ip = entities.get("ip_address")
        if ip and ip != "N/A" and total_logs > 1:
            ip_freq = ip_counts.get(ip, 0)
            percentage = (ip_freq / total_logs) * 100
            if percentage <= 15.0:
                msg = f"Rare IP Address: '{ip}' occurs in only {ip_freq} log(s) ({percentage:.1f}% of logs)"
                rec_anomalies.append(msg)
                global_insights.append({
                    "id": f"rare-ip-{rec_id}",
                    "type": "warning",
                    "title": "Uncommon Source IP Address",
                    "description": msg,
                    "record_id": rec_id
                })
                
        # 2. rare Operation check
        op = entities.get("operation")
        if op and op != "N/A" and total_logs > 1:
            op_freq = op_counts.get(op, 0)
            percentage = (op_freq / total_logs) * 100
            if percentage <= 15.0:
                short_op = op.split("/")[-1]
                msg = f"Rare Operation: '{short_op}' occurs in only {op_freq} log(s) ({percentage:.1f}% of logs)"
                rec_anomalies.append(msg)
                global_insights.append({
                    "id": f"rare-op-{rec_id}",
                    "type": "warning",
                    "title": "Rare API/Resource Operation",
                    "description": msg,
                    "record_id": rec_id
                })
                
        # 3. duration check (greater than 3 seconds)
        duration = raw_rec.get("durationMs")
        if duration is not None:
            try:
                d_val = float(duration)
                if d_val > 3000:
                    msg = f"Long Execution Time: Operation took {d_val/1000:.2f} seconds ({d_val} ms)"
                    rec_anomalies.append(msg)
                    global_insights.append({
                        "id": f"latency-{rec_id}",
                        "type": "critical",
                        "title": "High Latency Warning",
                        "description": msg,
                        "record_id": rec_id
                    })
            except (ValueError, TypeError):
                pass
                
        # 4. unique key check
        if isinstance(raw_rec, dict) and total_logs > 1:
            for k in raw_rec.keys():
                k_freq = key_counts.get(k, 0)
                percentage = (k_freq / total_logs) * 100
                if percentage <= 25.0:
                    msg = f"Unique Metadata: Record contains rare field '{k}'"
                    rec_anomalies.append(msg)
                    global_insights.append({
                        "id": f"rare-key-{k}-{rec_id}",
                        "type": "info",
                        "title": "Unique Metadata Field Detected",
                        "description": msg,
                        "record_id": rec_id
                    })
                    
        r["anomalies"] = rec_anomalies
        
        if rec_anomalies:
            logs_with_anomalies.append({
                "record_id": rec_id,
                "anomalies": rec_anomalies,
                "operation": entities.get("operation", "N/A"),
                "timestamp": entities.get("timestamp", "N/A")
            })
            
    # filter duplicates
    seen_descriptions = set()
    clean_insights = []
    for ins in global_insights:
        if ins["description"] not in seen_descriptions:
            seen_descriptions.add(ins["description"])
            clean_insights.append(ins)
            
    return {"logs_with_anomalies": logs_with_anomalies, "global_insights": clean_insights}

@app.get("/api/logs")
async def get_logs(doc_id: Optional[str] = None):
    # returns logs list with anomalies tags

    db = load_logs_db()
    if not db:
        return {"logs": []}
        
    records = []
    if doc_id:
        if doc_id not in db:
            raise HTTPException(status_code=404, detail="Document not found")
        records = db[doc_id]["records"]
    else:
        # Return all combined
        for d_id, data in db.items():
            records.extend(data["records"])
            
    # Run the anomaly scan to dynamically tag each log record
    detect_anomalies(records)
    
    return {"logs": records}

@app.get("/api/insights")
async def get_insights(doc_id: Optional[str] = None):
    # returns anomalies and unique insights
    db = load_logs_db()
    if not db:
        return {"insights": []}
        
    records = []
    if doc_id:
        if doc_id in db:
            records = db[doc_id]["records"]
    else:
        for d_id, data in db.items():
            records.extend(data["records"])
            
    results = detect_anomalies(records)
    return {"insights": results["global_insights"]}


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str):
    # delete log document from database and vector index
    db = load_logs_db()
    if doc_id in db:
        del db[doc_id]
        save_logs_db(db)
        vector_store.delete_document(doc_id)
        return {"status": "success", "message": f"Document {doc_id} deleted."}
    raise HTTPException(status_code=404, detail="Document not found")

@app.get("/api/stats")
async def get_stats(doc_id: Optional[str] = None):
    # calculates distribution counts for graphs
    db = load_logs_db()
    if not db:
        return {
            "total_logs": 0,
            "status_distribution": {},
            "operation_distribution": {},
            "severity_distribution": {},
            "ip_distribution": {},
            "timeline": []
        }
        
    records = []
    if doc_id:
        if doc_id in db:
            records = db[doc_id]["records"]
    else:
        for d_id, data in db.items():
            records.extend(data["records"])
            
    total_logs = len(records)
    status_dist = {}
    op_dist = {}
    severity_dist = {}
    ip_dist = {}
    timeline = {}
    
    for r in records:
        entities = r.get("entities", {})
        
        # Status count
        status = entities.get("status") or "Unknown"
        status_dist[status] = status_dist.get(status, 0) + 1
        
        # Operation count
        op = entities.get("operation") or "Unknown"
        if "/" in op:
            op = op.split("/")[-1]
        op_dist[op] = op_dist.get(op, 0) + 1
        
        # Severity count
        sev = entities.get("severity") or "Information"
        severity_dist[sev] = severity_dist.get(sev, 0) + 1
        
        # IP count
        ip = entities.get("ip_address") or "N/A"
        ip_dist[ip] = ip_dist.get(ip, 0) + 1
        
        # Timeline
        ts = entities.get("timestamp") or r.get("raw_record", {}).get("time")
        if ts and isinstance(ts, str):
            try:
                time_key = ts[:16].replace("T", " ")
                timeline[time_key] = timeline.get(time_key, 0) + 1
            except Exception:
                pass

    # sort results
    sorted_ops = dict(sorted(op_dist.items(), key=lambda x: x[1], reverse=True)[:10])
    sorted_ips = dict(sorted(ip_dist.items(), key=lambda x: x[1], reverse=True)[:10])
    sorted_timeline = [{"time": k, "count": v} for k, v in sorted(timeline.items())]

    return {
        "total_logs": total_logs,
        "status_distribution": status_dist,
        "operation_distribution": sorted_ops,
        "severity_distribution": severity_dist,
        "ip_distribution": sorted_ips,
        "timeline": sorted_timeline
    }

@app.post("/api/chat/rag")
async def chat_rag(request: RAGChatRequest):
    # RAG chatbot stream over indexed logs
    if not request.messages:
        raise HTTPException(status_code=400, detail="Messages list cannot be empty.")
        
    user_query = request.messages[-1].content
    
    # 1. get query embedding
    query_emb = get_embedding(user_query)
    
    # 2. find similar logs
    search_results = vector_store.similarity_search(query_emb, top_k=request.top_k, doc_id=request.doc_id)
    
    sources = []
    context_text = ""
    for idx, res in enumerate(search_results):
        chunk = res["chunk"]
        score = res["score"]
        sources.append({
            "doc_name": chunk["doc_name"],
            "score": score,
            "text": chunk["text"],
            "metadata": chunk["metadata"]
        })
        context_text += f"Source [{idx + 1}] - Log File: {chunk['doc_name']} (Similarity: {score:.2f})\n{chunk['text']}\n\n"

    # 3. create prompt template
    if context_text:
        augmented_prompt = (
            "You are a cyber security intelligence assistant. Answer the user's question regarding system audit log details using ONLY the context provided below.\n"
            "Analyze the log structures, IP addresses, operations, and status carefully.\n"
            "If the answer cannot be found in the context, reply exactly: 'Information not found in the uploaded logs. Please refine your question.'\n"
            "Be extremely specific: cite timestamps, IP addresses, resource IDs, and result messages where appropriate. Do not use outside knowledge.\n\n"
            f"--- CONTEXT LOGS ---\n{context_text.strip()}\n-----------------\n\n"
            f"Question: {user_query}"
        )
    else:
        augmented_prompt = (
            "You are a cyber security intelligence assistant. Answer the user's question.\n"
            "Since no logs context are provided, reply exactly: 'Information not found in the uploaded logs. Please upload logs to get started.'\n\n"
            f"Question: {user_query}"
        )

    # 4. format chat message history
    ollama_messages = []
    for m in request.messages[:-1]:
        ollama_messages.append({"role": m.role, "content": m.content})
    ollama_messages.append({"role": "user", "content": augmented_prompt})

    # check model name
    is_groq = "groq" in request.model.lower() or request.model.startswith(("llama-3.1-", "mixtral-", "gemma2-"))
    groq_key = load_groq_key()

    def generate_rag_stream():
        try:
            # yield matching files metadata first
            yield f"data: {json.dumps({'sources': sources})}\n\n"
            
            if is_groq and groq_key and groq_key != "your_groq_api_key_here":
                clean_model = request.model.replace(" (Groq)", "").strip()
                headers = {
                    "Authorization": f"Bearer {groq_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": clean_model,
                    "messages": ollama_messages,
                    "temperature": request.temperature,
                    "stream": True
                }
                
                resp = requests.post("https://api.groq.com/openai/v1/chat/completions", json=payload, headers=headers, stream=True)
                if resp.status_code != 200:
                    yield f"data: {json.dumps({'error': f'Groq error: {resp.text}'})}\n\n"
                    return
                    
                for line in resp.iter_lines():
                    if line:
                        decoded = line.decode('utf-8').strip()
                        if decoded.startswith("data: "):
                            data_str = decoded[6:].strip()
                            if data_str == "[DONE]":
                                yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
                                break
                            try:
                                chunk_json = json.loads(data_str)
                                choices = chunk_json.get("choices", [])
                                if choices:
                                    content_chunk = choices[0].get("delta", {}).get("content", "")
                                    finish_reason = choices[0].get("finish_reason")
                                    done = finish_reason is not None
                                    yield f"data: {json.dumps({'content': content_chunk, 'done': done})}\n\n"
                            except Exception:
                                pass
            else:
                payload = {
                    "model": request.model,
                    "messages": ollama_messages,
                    "options": {
                        "temperature": request.temperature
                    },
                    "stream": True
                }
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

# mount UI directory
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)

