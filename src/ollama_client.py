import ollama
import logging
import os
import json
from .prompts import RAG_PROMPT, INTENT_PROMPT

# Configuração de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Configuração ---
# Os nomes dos modelos podem ser configurados via variáveis de ambiente para flexibilidade.
LLM_MAIN_MODEL = os.getenv("LLM_MAIN_MODEL", "llama3.1:8b")
LLM_EMBED_MODEL = os.getenv("LLM_EMBED_MODEL", "nomic-embed-text")

# --- Inicialização do Cliente ---
# Tenta conectar ao servidor Ollama na inicialização do módulo.
try:
    client = ollama.Client()
    # Verifica se a conexão foi bem-sucedida listando os modelos disponíveis.
    client.list()
    logging.info(f"Cliente Ollama inicializado com sucesso. Conectado a: {os.getenv('OLLAMA_HOST', 'http://localhost:11434')}")
except Exception as e:
    logging.critical(f"FALHA CRÍTICA: Não foi possível conectar ao servidor Ollama. Verifique se o Ollama está em execução. Erro: {e}")
    client = None

# --- Funções Principais ---

def get_embedding(text: str) -> list[float] | None:
    """Gera um embedding (vetor numérico) para um texto usando o modelo de embedding."""
    if not client:
        logging.error("Cliente Ollama não está disponível.")
        return None
    try:
        response = client.embeddings(model=LLM_EMBED_MODEL, prompt=text)
        return response["embedding"]
    except Exception as e:
        logging.error(f"Falha ao gerar embedding para o texto '{text[:50]}...': {e}")
        return None

def get_intent(message: str) -> dict | None:
    """
    Analisa a mensagem de um usuário para extrair a intenção e as entidades.
    Retorna um dicionário Python parseado da resposta JSON do LLM.
    """
    if not client:
        logging.error("Cliente Ollama não está disponível.")
        return None

    prompt = INTENT_PROMPT.format(message=message)

    try:
        # Usa o parâmetro format="json" para instruir o Ollama a garantir uma saída JSON válida.
        response = client.chat(
            model=LLM_MAIN_MODEL,
            messages=[{'role': 'user', 'content': prompt}],
            options={'temperature': 0.0},  # Temperatura baixa para saídas mais previsíveis e consistentes.
            format="json"
        )

        response_text = response['message']['content']
        intent_data = json.loads(response_text)

        logging.info(f"Intenção extraída com sucesso: {intent_data}")
        return intent_data
    except json.JSONDecodeError as e:
        # Este erro é menos provável com format="json", mas é bom mantê-lo por segurança.
        logging.error(f"Falha ao decodificar o JSON da resposta do LLM: {e}")
        raw_response = response.get('message', {}).get('content', '') if 'response' in locals() else 'N/A'
        logging.error(f"Resposta crua do LLM: {raw_response}")
        return None
    except Exception as e:
        logging.error(f"Falha ao obter intenção para a mensagem '{message}': {e}")
        return None

def get_rag_answer(question: str, context: str) -> str | None:
    """
    Gera uma resposta para uma pergunta com base em um contexto fornecido (RAG).
    """
    if not client:
        logging.error("Cliente Ollama não está disponível.")
        return None

    prompt = RAG_PROMPT.format(context=context, question=question)

    try:
        response = client.chat(
            model=LLM_MAIN_MODEL,
            messages=[{'role': 'user', 'content': prompt}],
            options={'temperature': 0.2}  # Um pouco de criatividade para uma resposta mais natural, mas ainda factual.
        )
        answer = response['message']['content']
        logging.info(f"Resposta RAG gerada com sucesso para a pergunta: '{question}'")
        return answer
    except Exception as e:
        logging.error(f"Falha ao obter resposta RAG para a pergunta '{question}': {e}")
        return None
