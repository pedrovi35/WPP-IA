import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
from datetime import datetime
import os
import logging

# Configuração de logging para monitorar o que o módulo está fazendo.
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Configuração ---
# Em uma aplicação real, estas variáveis seriam carregadas de um arquivo .env
# para segurança e flexibilidade.
# A aplicação principal (app.py) será responsável por carregar as variáveis de ambiente.
GOOGLE_SHEETS_CREDENTIALS_FILE = os.getenv("GOOGLE_SHEETS_CREDENTIALS_FILE", "credentials.json")
SPREADSHEET_NAME = os.getenv("SPREADSHEET_NAME")
WORKSHEET_NAME = os.getenv("WORKSHEET_NAME", "Agendamentos")
EXCEL_FALLBACK_PATH = "data/agendamentos.xlsx"

# --- Funções Auxiliares ---

def _get_google_sheets_client():
    """Tenta autenticar com a API do Google Sheets usando o arquivo de credenciais."""
    try:
        # Define os escopos de permissão necessários para a API.
        scope = ["https://spreadsheets.google.com/feeds", 'https://www.googleapis.com/auth/spreadsheets',
                 "https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_name(GOOGLE_SHEETS_CREDENTIALS_FILE, scope)
        client = gspread.authorize(creds)
        return client
    except FileNotFoundError:
        logging.warning(f"Arquivo de credenciais do Google não encontrado em '{GOOGLE_SHEETS_CREDENTIALS_FILE}'. A integração com Google Sheets está desativada.")
        return None
    except Exception as e:
        logging.error(f"Falha ao autorizar com o Google Sheets: {e}")
        return None

def _save_to_google_sheets(data: dict):
    """Salva um dicionário de dados como uma nova linha na planilha do Google."""
    if not SPREADSHEET_NAME:
        raise ValueError("O nome da planilha (SPREADSHEET_NAME) não está configurado.")

    client = _get_google_sheets_client()
    if not client:
        raise ConnectionError("Não foi possível conectar ao Google Sheets.")

    sheet = client.open(SPREADSHEET_NAME).worksheet(WORKSHEET_NAME)

    # Garante uma ordem consistente das colunas.
    header = ["timestamp_utc", "nome", "servico", "data", "hora", "canal", "contato"]

    # Se a planilha estiver vazia ou o cabeçalho não existir, cria um.
    if not sheet.get_all_values() or sheet.row_values(1) != header:
        sheet.insert_row(header, 1)

    # Prepara a linha de dados na ordem correta do cabeçalho.
    row_data = [data.get(h, "") for h in header]
    sheet.append_row(row_data)
    logging.info(f"Agendamento para '{data.get('nome')}' salvo com sucesso no Google Sheets.")

def _save_to_excel(data: dict):
    """Salva os dados em um arquivo Excel local como fallback."""
    header = ["timestamp_utc", "nome", "servico", "data", "hora", "canal", "contato"]
    df_new_row = pd.DataFrame([data])

    try:
        # Se o arquivo já existe, lê os dados existentes e concatena a nova linha.
        if os.path.exists(EXCEL_FALLBACK_PATH):
            df_existing = pd.read_excel(EXCEL_FALLBACK_PATH)
            df_final = pd.concat([df_existing, df_new_row], ignore_index=True)
        else:
            # Se o arquivo não existe, o novo dado se torna o DataFrame.
            df_final = df_new_row

        # Garante a ordem das colunas e salva o arquivo.
        df_final = df_final[header]
        df_final.to_excel(EXCEL_FALLBACK_PATH, index=False)
        logging.info(f"Agendamento para '{data.get('nome')}' salvo com sucesso no arquivo Excel de fallback.")

    except Exception as e:
        logging.error(f"Falha crítica ao salvar no arquivo Excel de fallback: {e}")
        raise

# --- Função Pública Principal ---

def add_appointment(nome: str, servico: str, data: str, hora: str, contato: str):
    """
    Adiciona um novo agendamento, tentando primeiro o Google Sheets e usando o Excel como fallback.

    Retorna uma tupla (sucesso, meio_de_armazenamento).
    Ex: (True, "Google Sheets"), (True, "Excel Fallback"), (False, "Falha")
    """
    appointment_data = {
        "timestamp_utc": datetime.utcnow().isoformat(),
        "nome": nome,
        "servico": servico,
        "data": data,
        "hora": hora,
        "canal": "whatsapp",
        "contato": contato
    }

    try:
        # Tenta a opção primária.
        _save_to_google_sheets(appointment_data)
        return True, "Google Sheets"
    except Exception as e:
        logging.warning(f"Não foi possível salvar no Google Sheets (Erro: {e}). Usando o fallback para Excel.")
        try:
            # Tenta a opção de fallback.
            _save_to_excel(appointment_data)
            return True, "Excel Fallback"
        except Exception as e2:
            logging.critical(f"FALHA CRÍTICA: Não foi possível salvar o agendamento em nenhum dos meios. Erro do Excel: {e2}")
            return False, "Falha"
