import json
import os
import math

class VectorStore:
    def __init__(self, storage_path="data/vector_store.json"):
        self.storage_path = storage_path
        # Each entry: { "id": str, "doc_id": str, "doc_name": str, "text": str, "embedding": list[float] }
        self.chunks = []
        self.load()

    def load(self):
        """Loads vector store from JSON file."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.chunks = json.load(f)
            except Exception as e:
                print(f"Error loading vector store: {e}")
                self.chunks = []
        else:
            # Ensure data directory exists
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            self.chunks = []

    def save(self):
        """Saves vector store to JSON file."""
        try:
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self.chunks, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving vector store: {e}")

    def add_chunks(self, doc_id, doc_name, text_chunks, embeddings):
        """Adds chunks and their corresponding embeddings to the store."""
        for i, (text, emb) in enumerate(zip(text_chunks, embeddings)):
            chunk_id = f"{doc_id}_{i}"
            self.chunks.append({
                "id": chunk_id,
                "doc_id": doc_id,
                "doc_name": doc_name,
                "text": text,
                "embedding": emb
            })
        self.save()

    def delete_document(self, doc_id):
        """Deletes all chunks belonging to a specific document ID."""
        self.chunks = [c for c in self.chunks if c["doc_id"] != doc_id]
        self.save()

    def get_all_documents(self):
        """Returns metadata of all currently indexed documents."""
        docs = {}
        for c in self.chunks:
            doc_id = c["doc_id"]
            if doc_id not in docs:
                docs[doc_id] = {
                    "doc_id": doc_id,
                    "doc_name": c["doc_name"],
                    "chunk_count": 0
                }
            docs[doc_id]["chunk_count"] += 1
        return list(docs.values())

    def similarity_search(self, query_embedding, top_k=3, doc_id=None):
        """Performs cosine similarity search between query embedding and all documents (or filtered by doc_id)."""
        if not self.chunks or not query_embedding:
            return []

        results = []
        for chunk in self.chunks:
            # If doc_id filter is specified and doesn't match, skip
            if doc_id and chunk["doc_id"] != doc_id:
                continue
            score = self._cosine_similarity(query_embedding, chunk["embedding"])
            # Format return object
            results.append({
                "chunk": chunk,
                "score": float(score)
            })

        # Sort by similarity score descending
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def _cosine_similarity(self, v1, v2):
        """Calculates cosine similarity between two vectors."""
        if len(v1) != len(v2):
            return 0.0
        
        dot_product = sum(x * y for x, y in zip(v1, v2))
        norm_v1 = sum(x * x for x in v1) ** 0.5
        norm_v2 = sum(x * x for x in v2) ** 0.5
        
        if norm_v1 == 0.0 or norm_v2 == 0.0:
            return 0.0
            
        return dot_product / (norm_v1 * norm_v2)
