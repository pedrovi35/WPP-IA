from faster_whisper import WhisperModel
from pydub import AudioSegment
import io
import os
import logging

# Configuração de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Configuração do Modelo ---
# O tamanho do modelo e o tipo de computação podem ser definidos por variáveis de ambiente
# para permitir ajustes de performance vs. precisão sem alterar o código.
MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")  # Ex: "tiny", "base", "small", "medium", "large-v3"
COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "default")  # Ex: "int8", "float16", "float32"

# --- Carregamento do Modelo ---
# O modelo é carregado uma única vez quando este módulo é importado.
# Isso é muito mais eficiente do que carregá-lo a cada chamada de transcrição.
model = None
try:
    logging.info(f"Carregando modelo faster-whisper '{MODEL_SIZE}' (compute_type: {COMPUTE_TYPE})...")
    # Para a maioria das CPUs, o dispositivo "cpu" é o ideal.
    model = WhisperModel(MODEL_SIZE, device="cpu", compute_type=COMPUTE_TYPE)
    logging.info("Modelo faster-whisper carregado com sucesso.")
except Exception as e:
    logging.critical(f"FALHA CRÍTICA: Não foi possível carregar o modelo faster-whisper. A transcrição de áudio estará desativada. Erro: {e}")

# --- Função Principal de Transcrição ---

def transcribe_audio(audio_bytes: bytes) -> str | None:
    """
    Transcreve bytes de áudio (esperado no formato OGG/Opus do WhatsApp) para texto.

    Processo:
    1. Carrega os bytes do áudio OGG usando pydub.
    2. Converte o áudio para o formato WAV em memória, ajustando para mono e 16kHz.
    3. Usa o modelo faster-whisper para transcrever o áudio WAV para texto.

    Retorna o texto transcrito em caso de sucesso, ou None se ocorrer um erro.
    """
    if not model:
        logging.error("O modelo Whisper não está carregado. Não é possível transcrever o áudio.")
        return None

    try:
        # 1. Carrega os bytes do OGG a partir da memória.
        logging.info("Recebido áudio para transcrição. Carregando bytes...")
        audio_file = io.BytesIO(audio_bytes)
        audio = AudioSegment.from_ogg(audio_file)

        # 2. Converte para o formato WAV em memória.
        # Whisper funciona melhor com áudio mono e taxa de amostragem de 16kHz.
        audio = audio.set_frame_rate(16000).set_channels(1)

        # Prepara um buffer em memória para o arquivo WAV.
        wav_buffer = io.BytesIO()
        audio.export(wav_buffer, format="wav")
        wav_buffer.seek(0)  # "Rebobina" o buffer para o início.

        # 3. Transcreve com o faster-whisper.
        logging.info("Iniciando transcrição do áudio...")
        # O idioma "pt" ajuda o modelo a ser mais rápido e preciso para o português.
        segments, info = model.transcribe(wav_buffer, beam_size=5, language="pt")

        # Concatena todos os segmentos de texto detectados.
        transcribed_text = "".join(segment.text for segment in segments).strip()

        logging.info(f"Transcrição bem-sucedida. Idioma detectado: {info.language} (Probabilidade: {info.language_probability:.2f})")
        logging.info(f"Texto Transcrito: '{transcribed_text}'")

        return transcribed_text

    except Exception as e:
        logging.error(f"Ocorreu um erro durante a transcrição do áudio: {e}")
        return None
