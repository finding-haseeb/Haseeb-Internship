import json
import os
import math

# local vector store using a JSON file for storing log embeddings and metadata

class VectorStore:
    def __init__(self, storage_path="data/vector_store.json"):
        self.storage_path = storage_path
        self.chunks = []
        self.load()

    def load(self):
        # loads saved vectors from json file
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.chunks = json.load(f)
            except Exception as e:
                print(f"Error loading vector store: {e}")
                self.chunks = []
        else:
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            self.chunks = []

    def save(self):
        # saves vectors to json file
        try:
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self.chunks, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving vector store: {e}")

    def add_records(self, doc_id, doc_name, records, embeddings):
        # adds parsed records and embeddings to cache
        for i, (record, emb) in enumerate(zip(records, embeddings)):
            record_id = f"{doc_id}_{i}"
            text_representation = self._serialize_record_to_text(record)
            
            self.chunks.append({
                "id": record_id,
                "doc_id": doc_id,
                "doc_name": doc_name,
                "text": text_representation,
                "metadata": record,
                "embedding": emb
            })
        self.save()

    def delete_document(self, doc_id):
        # delete logs by doc_id
        self.chunks = [c for c in self.chunks if c["doc_id"] != doc_id]
        self.save()

    def get_all_documents(self):
        # return list of docs with counts
        docs = {}
        for c in self.chunks:
            doc_id = c["doc_id"]
            if doc_id not in docs:
                docs[doc_id] = {
                    "doc_id": doc_id,
                    "doc_name": c["doc_name"],
                    "record_count": 0
                }
            docs[doc_id]["record_count"] += 1
        return list(docs.values())

    def similarity_search(self, query_embedding, top_k=3, doc_id=None):
        # runs similarity search using cosine similarity
        if not self.chunks or not query_embedding:
            return []

        results = []
        for chunk in self.chunks:
            if doc_id and chunk["doc_id"] != doc_id:
                continue
                
            score = self._cosine_similarity(query_embedding, chunk["embedding"])
            
            results.append({
                "chunk": {
                    "id": chunk["id"],
                    "doc_id": chunk["doc_id"],

                    "doc_name": chunk["doc_name"],
                    "text": chunk["text"],
                    "metadata": chunk["metadata"]
                },
                "score": float(score)
            })

        # sort by similarity score
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def _cosine_similarity(self, v1, v2):
        # basic cosine similarity formula
        if len(v1) != len(v2):
            return 0.0
        
        # dot product
        dot_product = sum(x * y for x, y in zip(v1, v2))
        
        # magnitude
        norm_v1 = sum(x * x for x in v1) ** 0.5
        norm_v2 = sum(x * x for x in v2) ** 0.5
        
        # check division by zero
        if norm_v1 == 0.0 or norm_v2 == 0.0:
            return 0.0
            
        return dot_product / (norm_v1 * norm_v2)

    def _serialize_record_to_text(self, record: dict) -> str:
        # converts JSON dictionary to human readable string
        parts = []
        
        if "time" in record:
            parts.append(f"Timestamp: {record['time']}")
        if "operationName" in record:
            parts.append(f"Operation: {record['operationName']}")
        if "level" in record:
            parts.append(f"Level: {record['level']}")
        if "resultType" in record:
            parts.append(f"Result: {record['resultType']}")
        if "resultSignature" in record:
            parts.append(f"Result Detail: {record['resultSignature']}")
        if "callerIpAddress" in record:
            parts.append(f"IP Address: {record['callerIpAddress']}")
            
        if "resourceId" in record:
            parts.append(f"Resource ID: {record['resourceId']}")
        if "tenantId" in record:
            parts.append(f"Tenant ID: {record['tenantId']}")
            
        identity = record.get("identity", {})
        if isinstance(identity, dict):
            claims = identity.get("claims", {})
            if isinstance(claims, dict):
                name = claims.get("name") or claims.get("http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name")
                if name:
                    parts.append(f"User Name: {name}")
                obj_id = claims.get("http://schemas.microsoft.com/identity/claims/objectidentifier")
                if obj_id:
                    parts.append(f"User Object ID: {obj_id}")
            
            auth = identity.get("authorization", {})
            if isinstance(auth, dict):
                evidence = auth.get("evidence", {})
                if isinstance(evidence, dict) and "principalId" in evidence:
                    parts.append(f"Principal ID: {evidence['principalId']}")
                    
        properties = record.get("properties", {})
        if isinstance(properties, dict):
            msg = properties.get("message")
            if msg:
                parts.append(f"Message: {msg}")
            entity = properties.get("entity")
            if entity:
                parts.append(f"Target Entity: {entity}")
                
        if "message" in record and "operationName" not in record:
            parts.append(f"Log Message: {record['message']}")
        if "raw" in record:
            parts.append(f"Raw Log: {record['raw']}")
            
        if not parts:
            return json.dumps(record, ensure_ascii=False)
            
        return "\n".join(parts)

