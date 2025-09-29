# File: app/services/llm_service.py
import os
import sqlite3
import pandas as pd
from loguru import logger
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import pickle
import time 
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type 

# LangChain Imports
from langchain_core.prompts import PromptTemplate
from langchain_community.llms import Ollama
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain.chains import RetrievalQA
from langchain_core.output_parsers import StrOutputParser
from huggingface_hub.utils._errors import LocalEntryNotFoundError 

# Use a pre-trained sentence transformer model
model_name = "sentence-transformers/all-MiniLM-L6-v2"

# CRITICAL FIX: Wrap model loading with tenacity to handle download/cache errors
@retry(
    stop=stop_after_attempt(5), # Try 5 times total
    wait=wait_fixed(5),         # Wait 5 seconds between attempts
    retry=retry_if_exception_type(LocalEntryNotFoundError),
    before_sleep=lambda retry_state: logger.warning(f"Model cache error. Retrying model load in 5s (Attempt {retry_state.attempt_number})...")
)
def load_sentence_transformer_model():
    """Loads the SBERT model, retrying if the file download/cache is incomplete."""
    logger.info(f"Attempting to load Sentence Transformer model: {model_name}")
    # The SentenceTransformer constructor internally handles download/caching, which is where the error occurs
    return SentenceTransformer(model_name)

try:
    # Attempt to load the model on import, using the retry logic
    model = load_sentence_transformer_model()
    logger.success("Sentence Transformer model loaded successfully after retry.")
except Exception as e:
    logger.error(f"CRITICAL FAILURE: Failed to load Sentence Transformer model after 5 attempts: {e}")
    # If it fails after retries, set model to None so the app starts but the chat function breaks gracefully
    model = None 


class CustomVectorStore:
    def __init__(self, index_path="faiss_index.bin", doc_path="documents.pkl"):
        self.index_path = index_path
        self.doc_path = doc_path
        self.index = None
        self.documents = None
        
        # Add a short startup delay to wait for the model downloads if they just started
        if model is None:
            logger.warning("Model failed to load. Skipping vector store init.")
            return

        self.load_index()

    def create_index(self, texts, metadatas=None):
        if model is None:
            logger.error("Cannot create index, Sentence Transformer model is missing.")
            return

        # Rest of the creation logic remains the same
        embeddings = model.encode(texts)
        self.index = faiss.IndexFlatL2(embeddings.shape[1])
        self.index.add(np.array(embeddings).astype('float32'))
        
        self.documents = [Document(page_content=text, metadata=md) for text, md in zip(texts, metadatas)]

        # Save the index and documents
        faiss.write_index(self.index, self.index_path)
        with open(self.doc_path, "wb") as f:
            pickle.dump(self.documents, f)
        logger.info("FAISS index and documents created and saved.")

    def load_index(self):
        if os.path.exists(self.index_path) and os.path.exists(self.doc_path):
            self.index = faiss.read_index(self.index_path)
            with open(self.doc_path, "rb") as f:
                self.documents = pickle.load(f)
            logger.info("FAISS index and documents loaded from disk.")
        else:
            logger.info("No existing index found. Will create a new one.")
            self.index = None
            self.documents = None

    def search(self, query: str, k: int = 4):
        if self.index is None or model is None:
            logger.error("Vector store not initialized. Cannot perform search.")
            return [Document(page_content="Error: Model or Index not ready.", metadata={"source": "system"})]
            
        query_embedding = model.encode([query])
        D, I = self.index.search(np.array(query_embedding).astype('float32'), k)
        return [self.documents[i] for i in I[0]]

def get_db_schema():
    """Retrieve the database schema as a string."""
    # This function should only connect to SQLite; no session needed.
    conn = sqlite3.connect('finops.db')
    cursor = conn.cursor()
    
    schema_info = {}
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()

    for table_name in tables:
        table_name = table_name[0]
        cursor.execute(f"PRAGMA table_info({table_name});")
        columns = cursor.fetchall()
        schema = {col[1]: col[2] for col in columns}
        schema_info[table_name] = schema

    conn.close()
    return str(schema_info)

def get_llm_chain():
    """Returns the LLM chain for RAG Q&A."""
    llm = Ollama(base_url=os.getenv("OLLAMA_BASE_URL", "http://ollama:11434"), model=os.getenv("LLM_MODEL", "llama3"))
    vector_store = CustomVectorStore()
    
    if vector_store.index is None:
        # Create the index only if it doesn't exist and the model loaded
        with open("finops_tips.md", "r") as f:
            finops_tips = f.read()
        
        texts = [finops_tips]
        metadatas = [{"source": "finops_tips.md"}]
        vector_store.create_index(texts, metadatas)

    retriever = vector_store
    
    # RAG prompt template
    qa_prompt = PromptTemplate(
        template="""
        You are a FinOps expert. Your task is to analyze cloud cost data and provide actionable recommendations.
        Use the following pieces of context to answer the user's question.
        
        Context:
        {context}
        
        Database Schema:
        {db_schema}
        
        Question: {question}
        
        Answer with sources, and if a chart or table is relevant for numeric questions, provide the data in a clear, structured format.
        Provide 1-3 specific next steps for the user based on your answer.
        
        Example Answer Format:
        Answer:
        The total spend in May was $X.
        
        Table:
        | Service | Cost ($) |
        |---|---|
        | VM | X |
        | Storage | Y |
        
        Sources:
        - Billing Data Table
        - Your FinOps Tips document
        
        Next Steps:
        1. Review the top cost drivers.
        2. ...
        """,
        input_variables=["context", "db_schema", "question"],
    )

    def format_docs(docs):
        return "\n\n".join([d.page_content for d in docs])

    chain = (
        {"context": retriever.search, 
         "question": lambda x: x["question"], 
         "db_schema": lambda x: get_db_schema()} # FIX: Wrap in lambda to ignore positional arg
        | qa_prompt
        | llm
        | StrOutputParser()
    )
    
    return chain