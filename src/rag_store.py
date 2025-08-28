import chromadb
import json
import logging
import os

# Adiciona o diretório pai ao path para permitir imports relativos, como 'from . import ...'
# Isso é útil quando o script é executado diretamente.
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import ollama_client

# Configuração de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Configuração ---
# Caminhos e nomes são centralizados aqui para fácil modificação.
FAQ_FILE_PATH = "data/faqs.json"
CHROMA_DB_PATH = "data/chroma_db"
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "faq_collection")

# --- Lógica Principal de Indexação ---

def setup_rag_storage():
    """
    Lê os FAQs de um arquivo JSON, gera embeddings para cada um e os armazena no ChromaDB.
    Este script é projetado para ser idempotente: executá-lo novamente não criará duplicatas
    se os IDs dos FAQs permanecerem os mesmos.
    """
    # 1. Carrega os dados do arquivo de FAQs.
    try:
        with open(FAQ_FILE_PATH, 'r', encoding='utf-8') as f:
            faqs = json.load(f)
        logging.info(f"Carregados {len(faqs)} FAQs de '{FAQ_FILE_PATH}'.")
    except FileNotFoundError:
        logging.error(f"Arquivo de FAQ não encontrado em '{FAQ_FILE_PATH}'. Abortando.")
        return
    except json.JSONDecodeError:
        logging.error(f"Erro ao decodificar o JSON de '{FAQ_FILE_PATH}'. Verifique a formatação do arquivo.")
        return

    # 2. Inicializa o cliente do ChromaDB para armazenamento persistente.
    try:
        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        collection = client.get_or_create_collection(name=COLLECTION_NAME)
        logging.info(f"Conectado ao ChromaDB em '{CHROMA_DB_PATH}' e coleção '{COLLECTION_NAME}' assegurada.")
    except Exception as e:
        logging.error(f"Falha ao inicializar o ChromaDB: {e}")
        return

    # 3. Prepara os documentos, embeddings e IDs para o ChromaDB.
    documents_to_add = []
    embeddings_to_add = []
    ids_to_add = []

    existing_ids = set(collection.get(include=[])['ids'])
    logging.info(f"Encontrados {len(existing_ids)} documentos existentes na coleção.")

    logging.info("Processando FAQs e gerando embeddings...")
    for i, faq in enumerate(faqs):
        faq_id = f"faq_{i}"

        # Pula FAQs que já foram indexados para evitar reprocessamento desnecessário.
        if faq_id in existing_ids:
            continue

        question = faq.get("question")
        answer = faq.get("answer")

        if not question or not answer:
            logging.warning(f"Pulando item de FAQ no índice {i} por falta de 'question' ou 'answer'.")
            continue

        # Combina pergunta e resposta para criar um documento com mais contexto.
        content = f"Pergunta: {question}\nResposta: {answer}"

        # Usa nosso cliente Ollama para gerar o embedding.
        embedding = ollama_client.get_embedding(content)

        if embedding:
            documents_to_add.append(content)
            embeddings_to_add.append(embedding)
            ids_to_add.append(faq_id)
        else:
            logging.warning(f"Não foi possível gerar embedding para o FAQ: '{question}'. Pulando.")

    # 4. Adiciona os novos documentos ao ChromaDB.
    if ids_to_add:
        try:
            collection.add(
                embeddings=embeddings_to_add,
                documents=documents_to_add,
                ids=ids_to_add
            )
            logging.info(f"Adicionados {len(ids_to_add)} novos documentos à coleção '{COLLECTION_NAME}' no ChromaDB.")
        except Exception as e:
            logging.error(f"Falha ao adicionar documentos ao ChromaDB: {e}")
    else:
        logging.info("Nenhum FAQ novo para adicionar. O banco de dados já está atualizado.")

# --- Bloco de Execução ---
# Permite que o script seja executado diretamente do terminal com `python src/rag_store.py`.
if __name__ == "__main__":
    logging.info("Iniciando processo de configuração do armazenamento RAG...")
    if ollama_client.client:
        setup_rag_storage()
        logging.info("Processo de configuração do RAG finalizado.")
    else:
        logging.error("Cliente Ollama não inicializado. Abortando o script. Verifique se o servidor Ollama está em execução.")
