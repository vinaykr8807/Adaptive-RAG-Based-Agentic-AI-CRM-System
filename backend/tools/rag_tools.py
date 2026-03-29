import faiss
import pickle
import numpy as np
import os
from sentence_transformers import SentenceTransformer

KB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "NEW FAISS")
MODEL_NAME = 'all-MiniLM-L6-v2'

class SupportKnowledgeBase:
    def __init__(self, dir_path=KB_DIR):
        self.index_path = os.path.join(dir_path, "index.faiss")
        self.docs_path = os.path.join(dir_path, "documents.pkl")
        self.model = SentenceTransformer(MODEL_NAME)
        self.index = None
        self.documents = None
        
        self.load_index()

    def load_index(self):
        if not os.path.exists(self.index_path) or not os.path.exists(self.docs_path):
            raise FileNotFoundError(f"FAISS index missing at {KB_DIR}. Run initialization script.")
            
        self.index = faiss.read_index(self.index_path)
        with open(self.docs_path, "rb") as f:
            self.documents = pickle.load(f)
            
    def search(self, query: str, top_k: int = 5):
        """Perform semantic search on the KB and return top documents."""
        query_vector = self.model.encode([query])
        distances, indices = self.index.search(np.array(query_vector).astype('float32'), top_k)
        
        results = []
        for i, idx in enumerate(indices[0]):
            if idx != -1:  # Ensure a valid index was found
                # Extract text and metadata from the document dictionary
                doc = self.documents[idx]
                if isinstance(doc, dict):
                    text = doc.get("text", "")
                    meta = doc.get("metadata", {})
                    content_str = f"[{meta.get('source', 'System')}]: {text}"
                else:
                    content_str = str(doc)
                    
                results.append({
                    "score": float(distances[0][i]),
                    "content": content_str
                })
        return results

# Singleton-like instance for FastAPI server
kb_instance = None
def get_support_kb():
    global kb_instance
    if kb_instance is None:
        kb_instance = SupportKnowledgeBase()
    return kb_instance

def rag_search_tool(query: str) -> str:
    """Tool function used by the Agent to find answers in knowledge base."""
    kb = get_support_kb()
    results = kb.search(query)
    
    if not results:
        return "No relevant historical semantic data found."
    
    context = "\n---\n".join([r['content'] for r in results])
    return f"Historical Context from E-Commerce & Customer Datasets:\n{context}"
