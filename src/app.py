import os
import logging
import json
from fastapi import FastAPI, Request, Response, BackgroundTasks, HTTPException
from pydantic_settings import BaseSettings
from pydantic import Field
import uvicorn
import chromadb
from contextlib import asynccontextmanager

# --- Módulos do Projeto ---
# Garante que os módulos locais sejam encontrados
from src import whatsapp, speech, ollama_client, sheets, prompts
from src.whatsapp_web import WhatsAppWebConnector

# --- Configuração de Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# --- Carregamento de Configurações ---
# Usa Pydantic para validar e carregar configurações de variáveis de ambiente.
class Settings(BaseSettings):
    WHATSAPP_API_TOKEN: str
    WHATSAPP_PHONE_NUMBER_ID: str
    WHATSAPP_VERIFY_TOKEN: str
    SPREADSHEET_NAME: str
    GOOGLE_SHEETS_CREDENTIALS_FILE: str = "credentials.json"
    OLLAMA_HOST: str = "http://localhost:11434"
    LLM_MAIN_MODEL: str = "llama3.1:8b"
    LLM_EMBED_MODEL: str = "nomic-embed-text"
    WHISPER_MODEL_SIZE: str = "base"
    CHROMA_DB_PATH: str = "data/chroma_db"
    CHROMA_COLLECTION: str = "faq_collection"

    class Config:
        env_file = ".env"
        env_file_encoding = 'utf-8'

try:
    settings = Settings()
    # Passa as configurações para os módulos que dependem delas.
    # Esta é uma forma de injeção de dependência manual.
    os.environ['WHATSAPP_API_TOKEN'] = settings.WHATSAPP_API_TOKEN
    os.environ['WHATSAPP_PHONE_NUMBER_ID'] = settings.WHATSAPP_PHONE_NUMBER_ID
    os.environ['WHATSAPP_VERIFY_TOKEN'] = settings.WHATSAPP_VERIFY_TOKEN
    os.environ['SPREADSHEET_NAME'] = settings.SPREADSHEET_NAME
    os.environ['GOOGLE_SHEETS_CREDENTIALS_FILE'] = settings.GOOGLE_SHEETS_CREDENTIALS_FILE
except Exception as e:
    logger.critical(f"FALHA CRÍTICA: Não foi possível carregar as configurações do arquivo .env. Erro: {e}")
    exit(1)


# --- Gerenciamento do Ciclo de Vida da Aplicação (Lifespan) ---
whatsapp_web_connector = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia a inicialização e o encerramento de recursos."""
    global whatsapp_web_connector
    logger.info("Iniciando o ciclo de vida da aplicação...")
    # Inicializa o conector do WhatsApp Web
    whatsapp_web_connector = WhatsAppWebConnector()

    yield # A aplicação está em execução

    logger.info("Encerrando o ciclo de vida da aplicação...")
    # Encerra a conexão do Selenium de forma limpa
    if whatsapp_web_connector:
        whatsapp_web_connector.close()

# --- Inicialização da Aplicação e Clientes ---
app = FastAPI(lifespan=lifespan)

# Inicializa o cliente ChromaDB para busca RAG
try:
    chroma_client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
    faq_collection = chroma_client.get_collection(name=settings.CHROMA_COLLECTION)
    logger.info("Cliente ChromaDB inicializado e coleção de FAQs carregada com sucesso.")
except Exception as e:
    logger.error(f"Não foi possível inicializar o ChromaDB ou carregar a coleção. A funcionalidade de FAQ não funcionará. Erro: {e}")
    faq_collection = None


# --- Lógica de Processamento Principal (executada em background) ---

def handle_message(payload: dict):
    """Função principal que processa a mensagem recebida."""
    parsed_data = whatsapp.parse_webhook_payload(payload)
    if not parsed_data:
        logger.info("Payload não continha uma mensagem de usuário válida. Ignorando.")
        return

    from_number = parsed_data['from_number']
    msg_type = parsed_data['type']
    user_text = ""

    try:
        if msg_type == 'text':
            user_text = parsed_data['text']
            logger.info(f"Mensagem de texto recebida de {from_number}: '{user_text}'")
        elif msg_type == 'audio':
            logger.info(f"Mensagem de áudio recebida de {from_number}.")
            media_id = parsed_data['media_id']
            audio_bytes = whatsapp.get_media_bytes(media_id)
            if audio_bytes:
                user_text = speech.transcribe_audio(audio_bytes)
                if not user_text:
                    logger.warning("A transcrição do áudio resultou em texto vazio.")
                    whatsapp.send_text(from_number, "Desculpe, não consegui entender o seu áudio. Pode tentar novamente?")
                    return
            else:
                logger.error("Falha ao baixar o áudio.")
                return
        else:
            # Ignora outros tipos de mensagem
            return

        # Etapa de Classificação de Intenção
        intent_data = ollama_client.get_intent(user_text)
        if not intent_data:
            logger.error("Não foi possível obter a intenção do LLM.")
            whatsapp.send_text(from_number, "Desculpe, estou com um problema para processar sua solicitação no momento.")
            return

        intent = intent_data.get("intent")
        logger.info(f"Intenção detectada: {intent}")

        # Roteamento baseado na Intenção
        if intent == "AGENDAMENTO":
            handle_agendamento(from_number, intent_data)
        elif intent == "FAQ":
            handle_faq(from_number, user_text)
        else: # OUTRO
            handle_outro(from_number)

    except Exception as e:
        logger.critical(f"Erro inesperado no processamento da mensagem: {e}", exc_info=True)
        whatsapp.send_text(from_number, "Ocorreu um erro inesperado. Já estou verificando.")

def handle_agendamento(from_number: str, data: dict):
    """Lida com a lógica de agendamento."""
    nome = data.get('nome')
    servico = data.get('servico')
    data_ag = data.get('data')
    hora = data.get('hora')

    # Verifica se todos os campos necessários foram extraídos
    if all([nome, servico, data_ag, hora]):
        success, medium = sheets.add_appointment(nome, servico, data_ag, hora, from_number)
        if success:
            confirmation_msg = f"Agendamento confirmado para {nome}, serviço de {servico}, no dia {data_ag} às {hora}. Salvo em: {medium}."
            whatsapp.send_text(from_number, confirmation_msg)
        else:
            whatsapp.send_text(from_number, "Houve um erro ao salvar seu agendamento. Por favor, tente novamente mais tarde.")
    else:
        # Se faltar alguma informação, pede ao usuário
        missing_fields = []
        if not servico: missing_fields.append("o serviço desejado")
        if not data_ag: missing_fields.append("a data")
        if not hora: missing_fields.append("a hora")

        if missing_fields:
            whatsapp.send_text(from_number, f"Entendi que você quer agendar. Para continuar, por favor, informe {', '.join(missing_fields)}.")
        else:
             whatsapp.send_text(from_number, "Não consegui entender todos os detalhes do agendamento. Pode reformular, por favor?")


def handle_faq(from_number: str, question: str):
    """Lida com a lógica de busca por resposta em FAQ (RAG)."""
    if not faq_collection:
        logger.error("Coleção de FAQ não está disponível para a busca.")
        whatsapp.send_text(from_number, "A função de perguntas e respostas está temporariamente indisponível.")
        return

    embedding = ollama_client.get_embedding(question)
    if not embedding:
        logger.error("Não foi possível gerar embedding para a pergunta do usuário.")
        handle_outro(from_number) # Fallback para resposta genérica
        return

    try:
        results = faq_collection.query(
            query_embeddings=[embedding],
            n_results=2 # Pega os 2 resultados mais próximos para dar mais contexto
        )

        context = "\n\n".join(results['documents'][0])
        logger.info(f"Contexto recuperado do ChromaDB para a pergunta: '{question}'")

        answer = ollama_client.get_rag_answer(question, context)
        if answer:
            whatsapp.send_text(from_number, answer)
        else:
            handle_outro(from_number) # Fallback

    except Exception as e:
        logger.error(f"Erro ao consultar o ChromaDB: {e}")
        handle_outro(from_number) # Fallback

def handle_outro(from_number: str):
    """Lida com intenções não reconhecidas ou conversas informais."""
    response = "Olá! Sou uma secretária eletrônica. Posso ajudar com agendamentos de serviços ou responder a perguntas sobre nosso funcionamento. Como posso te ajudar?"
    whatsapp.send_text(from_number, response)


# --- Endpoints da API ---

@app.get("/")
def health_check():
    # A importação de datetime é movida para cá para evitar conflito de nome se não for usada em outro lugar globalmente.
    from datetime import datetime
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}

@app.post("/login/whatsapp-web")
async def login_whatsapp_web(background_tasks: BackgroundTasks):
    """
    Inicia o processo de login no WhatsApp Web via Selenium.
    """
    global whatsapp_web_connector
    if not whatsapp_web_connector:
        raise HTTPException(status_code=500, detail="Conector do WhatsApp Web não inicializado.")

    if whatsapp_web_connector.is_logged_in():
        return {"status": "success", "message": "Sessão do WhatsApp Web já está ativa."}

    # Executa o login em background para não bloquear a resposta
    background_tasks.add_task(whatsapp_web_connector.login)

    return {
        "status": "pending",
        "message": "Processo de login iniciado. Um QR code será gerado em 'qr.png'. Por favor, escaneie-o."
    }

@app.get("/webhook")
def verify_webhook(request: Request):
    """Verifica o webhook do WhatsApp (configuração inicial)."""
    is_valid, challenge = whatsapp.verify_webhook(request.query_params)
    if is_valid:
        logger.info(f"Webhook verificado com sucesso, retornando challenge: {challenge}")
        return Response(content=challenge, media_type="text/plain", status_code=200)
    else:
        logger.warning("Falha na verificação do webhook.")
        raise HTTPException(status_code=403, detail="Verify token mismatch")

@app.post("/webhook")
async def webhook_notification(request: Request, background_tasks: BackgroundTasks):
    """Recebe as notificações de mensagens do WhatsApp."""
    payload = await request.json()
    logger.info("Payload recebido no webhook:")
    logger.info(json.dumps(payload, indent=2))

    # Adiciona a tarefa de processamento em background e retorna 200 OK imediatamente.
    # Isso é crucial para não dar timeout na API do WhatsApp.
    if payload.get('entry', [{}])[0].get('changes', [{}])[0].get('value', {}).get('messages'):
        background_tasks.add_task(handle_message, payload)

    return Response(status_code=200)


# --- Execução da Aplicação ---
if __name__ == "__main__":
    logger.info("Iniciando servidor FastAPI...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
