# WhatsApp Secretária Eletrônica com Ollama

Este projeto é uma plataforma completa de automação conversacional para WhatsApp, projetada para rodar localmente usando Ollama. Ele oferece uma solução de secretária eletrônica inteligente, capaz de responder perguntas frequentes, agendar compromissos e transcrever áudios, tudo isso mantendo a soberania sobre seus dados e sem custos recorrentes de APIs de terceiros (exceto a da Meta).

## ✨ Funcionalidades

- **Busca com RAG (Retrieval-Augmented Generation)**: Responde a perguntas de usuários com base em um arquivo de FAQs (`data/faqs.json`), minimizando alucinações e garantindo respostas precisas.
- **Agendamento Inteligente**: Extrai automaticamente a intenção de agendamento e as informações relevantes (nome, serviço, data, hora) da conversa.
- **Persistência de Dados Flexível**: Salva os agendamentos em uma planilha do **Google Sheets** e, em caso de falha, utiliza um arquivo **Excel local** como fallback, garantindo que nenhum dado seja perdido.
- **Transcrição de Áudio**: Converte mensagens de voz do WhatsApp (formato OGG/Opus) em texto usando `faster-whisper`, permitindo que o bot entenda também os áudios.
- **100% Local com Ollama**: Todo o processamento de linguagem natural é feito localmente com Ollama, garantindo privacidade e customização ilimitada.
- **Arquitetura Robusta**: Construído com FastAPI e `pydantic-settings` para um servidor web rápido e configuração validada. O processamento de mensagens é feito em background para evitar timeouts.

## 🏗️ Arquitetura

O fluxo de uma mensagem funciona da seguinte forma:

1.  O usuário envia uma mensagem (texto ou áudio) para o número do WhatsApp.
2.  A API do WhatsApp Cloud envia uma notificação para o endpoint `/webhook` da nossa aplicação FastAPI.
3.  A aplicação retorna `200 OK` imediatamente e inicia uma tarefa em background.
4.  **Se for áudio**, o áudio é baixado e transcrito para texto pelo módulo `speech.py`.
5.  O texto é enviado ao `ollama_client.py` para **extrair a intenção** (Agendamento, FAQ ou Outro).
6.  **Se a intenção for FAQ**:
    - O sistema busca os documentos mais relevantes no **ChromaDB**.
    - Envia os documentos (contexto) e a pergunta para o LLM gerar uma resposta.
7.  **Se a intenção for Agendamento**:
    - O sistema verifica se todas as informações foram extraídas.
    - Se sim, salva na planilha via `sheets.py` e confirma com o usuário.
    - Se não, pede as informações faltantes.
8.  A resposta final é enviada de volta ao usuário através do `whatsapp.py`.

## 🚀 Instalação e Execução

Siga estes passos para configurar e executar o projeto em seu ambiente local.

### 1. Pré-requisitos

- **Python 3.9+**
- **Ollama**: Certifique-se de que o Ollama está instalado e em execução. Você pode baixá-lo em [ollama.com](https://ollama.com/).
- **ffmpeg**: Necessário para a conversão de áudio com `pydub`. Instale-o através do gerenciador de pacotes do seu sistema (ex: `sudo apt install ffmpeg` ou `brew install ffmpeg`).

### 2. Baixe os Modelos do Ollama

Você precisará de dois modelos. Execute os seguintes comandos no seu terminal:

```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

### 3. Clone e Configure o Projeto

```bash
# Clone este repositório (ou apenas baixe os arquivos)
# git clone https://...
# cd whatsapp-ollama-bot

# Crie um ambiente virtual e ative-o
python -m venv venv
source venv/bin/activate  # No Windows: venv\Scripts\activate

# Instale as dependências
pip install -r requirements.txt
```

### 4. Configure as Variáveis de Ambiente

Copie o arquivo de exemplo e preencha com suas credenciais:

```bash
cp .env.example .env
```

Agora, edite o arquivo `.env` e preencha **todas** as variáveis, especialmente as da API do WhatsApp.

### 5. Configure as Credenciais do Google Sheets (Opcional)

Se você deseja usar o salvamento em Google Sheets, siga estes passos:
1.  Siga um guia para criar uma **Conta de Serviço** no Google Cloud Platform. [Tutorial do gspread](https://docs.gspread.org/en/latest/oauth2.html#for-bots-using-service-account).
2.  Baixe o arquivo de credenciais **JSON**.
3.  Renomeie o arquivo para `credentials.json` e coloque-o na **raiz do projeto**.
4.  Abra o arquivo JSON e encontre o email do cliente (ex: `...gserviceaccount.com`).
5.  Vá até sua Planilha Google, clique em "Compartilhar" e adicione este email como **Editor**.

### 6. Indexe os Dados de FAQ

Antes de iniciar o servidor, você precisa popular o banco de dados vetorial com seus FAQs.

```bash
python -m src.rag_store
```

Este comando irá ler `data/faqs.json`, gerar os embeddings e salvá-los no ChromaDB (em `data/chroma_db`). Você só precisa executar este comando novamente se alterar o arquivo `faqs.json`.

### 7. Inicie o Servidor

Finalmente, inicie a aplicação FastAPI:

```bash
python -m src.app
```

O servidor estará rodando em `http://localhost:8000`. Você precisará expor este servidor à internet usando uma ferramenta como **ngrok** para que a API do WhatsApp possa alcançá-lo.

Exemplo com ngrok: `ngrok http 8000`. Use a URL `https://...ngrok-free.app/webhook` para configurar no painel da Meta.

## 📁 Estrutura do Projeto

```
.
├── data/
│   ├── faqs.json           # Arquivo com as perguntas e respostas para o RAG.
│   ├── agendamentos.xlsx   # Arquivo de fallback para salvar agendamentos.
│   └── chroma_db/          # Banco de dados vetorial persistente do ChromaDB.
├── src/
│   ├── app.py              # Aplicação principal FastAPI, orquestra tudo.
│   ├── ollama_client.py    # Cliente para interagir com os modelos no Ollama.
│   ├── whatsapp.py         # Módulo para se comunicar com a API do WhatsApp Cloud.
│   ├── speech.py           # Módulo para transcrição de áudio.
│   ├── sheets.py           # Módulo para salvar dados no Google Sheets/Excel.
│   ├── rag_store.py        # Script para indexar os FAQs no ChromaDB.
│   └── prompts.py          # Armazena os prompts usados para guiar o LLM.
├── .env                    # Arquivo com suas credenciais (NÃO ENVIE PARA O GIT).
├── .env.example            # Arquivo de exemplo para as variáveis de ambiente.
├── requirements.txt        # Lista de dependências Python.
└── README.md               # Este arquivo.
```
