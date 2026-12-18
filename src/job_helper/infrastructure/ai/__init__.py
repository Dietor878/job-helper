"""Infraestructura de IA: memoria semántica con Mem0 y modelo local.

Los embeddings van por la API de OpenCode; Mem0 se llama sin inferencia y el
chat no se usa. Los vectores se guardan en una instancia propia de Qdrant,
separada del RAG. La carta y el CV los redacta un modelo local servido por
llama.cpp (`local_llm.py`).
"""
