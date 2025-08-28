import requests
import os
import logging
import json

# Configuração de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Configuração ---
# As variáveis de ambiente serão carregadas pela aplicação principal (app.py)
# e o os.getenv irá lê-las.
WHATSAPP_API_TOKEN = os.getenv("WHATSAPP_API_TOKEN")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN")

API_VERSION = "v20.0"
BASE_URL = f"https://graph.facebook.com/{API_VERSION}"

# --- Funções de Comunicação com a API ---

def send_text(to: str, message: str):
    """Envia uma mensagem de texto para um número do WhatsApp."""
    if not all([WHATSAPP_API_TOKEN, WHATSAPP_PHONE_NUMBER_ID]):
        logging.error("Configurações do WhatsApp (TOKEN ou PHONE_ID) ausentes. Não é possível enviar mensagem.")
        return None

    url = f"{BASE_URL}/{WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_API_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": message},
    }

    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        logging.info(f"Mensagem de texto enviada com sucesso para {to}.")
        return response.json()
    except requests.exceptions.RequestException as e:
        logging.error(f"Falha ao enviar mensagem de texto para {to}: {e}")
        if e.response:
            logging.error(f"Corpo da resposta: {e.response.text}")
        return None

def get_media_url(media_id: str) -> str | None:
    """Recupera a URL pública de um objeto de mídia do WhatsApp."""
    if not WHATSAPP_API_TOKEN:
        logging.error("Token da API do WhatsApp ausente. Não é possível obter a URL da mídia.")
        return None

    url = f"{BASE_URL}/{media_id}"
    headers = {"Authorization": f"Bearer {WHATSAPP_API_TOKEN}"}

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        media_data = response.json()
        logging.info(f"URL da mídia para o ID {media_id} recuperada com sucesso.")
        return media_data.get("url")
    except requests.exceptions.RequestException as e:
        logging.error(f"Falha ao obter a URL da mídia para o ID {media_id}: {e}")
        return None

def get_media_bytes(media_id: str) -> bytes | None:
    """Baixa o arquivo de mídia do WhatsApp como bytes."""
    media_url = get_media_url(media_id)
    if not media_url:
        return None

    headers = {"Authorization": f"Bearer {WHATSAPP_API_TOKEN}"}

    try:
        response = requests.get(media_url, headers=headers)
        response.raise_for_status()
        logging.info(f"Bytes da mídia para o ID {media_id} baixados com sucesso.")
        return response.content
    except requests.exceptions.RequestException as e:
        logging.error(f"Falha ao baixar a mídia para o ID {media_id}: {e}")
        return None

# --- Funções de Webhook ---

def verify_webhook(query_params: dict) -> tuple[bool, str]:
    """Verifica a requisição de assinatura do webhook da Meta."""
    mode = query_params.get("hub.mode")
    token = query_params.get("hub.verify_token")
    challenge = query_params.get("hub.challenge")

    if mode == "subscribe" and token == WHATSAPP_VERIFY_TOKEN:
        logging.info("Webhook verificado com sucesso!")
        return True, challenge
    else:
        logging.warning(f"Falha na verificação do webhook. Modo: {mode}, Token esperado: {WHATSAPP_VERIFY_TOKEN}, Token recebido: {token}")
        return False, ""

def parse_webhook_payload(payload: dict) -> dict | None:
    """
    Analisa o payload do webhook para extrair dados relevantes da mensagem.
    Retorna um dicionário com os dados ou None se não for uma mensagem de usuário.
    """
    try:
        # Estrutura do payload: https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks/payload-examples
        entry = payload.get('entry', [])
        if not entry: return None

        changes = entry[0].get('changes', [])
        if not changes: return None

        value = changes[0].get('value', {})
        if 'messages' not in value:
            # Não é uma notificação de mensagem (pode ser de status, etc.)
            return None

        message = value['messages'][0]
        message_type = message['type']

        from_number = message['from']

        data = {
            "from_number": from_number,
            "type": message_type,
            "message_id": message['id'] # Útil para rastreamento
        }

        if message_type == 'text':
            data['text'] = message['text']['body']
        elif message_type == 'audio':
            data['media_id'] = message['audio']['id']
        else:
            # Ignora outros tipos de mensagem (imagem, sticker, etc.)
            logging.info(f"Tipo de mensagem ignorado: {message_type}")
            return None

        logging.info(f"Payload do webhook analisado com sucesso: {data}")
        return data

    except (KeyError, IndexError) as e:
        logging.error(f"Erro ao analisar o payload do webhook: {e}. Payload: {json.dumps(payload)}")
        return None
