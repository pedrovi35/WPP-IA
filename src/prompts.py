# src/prompts.py

RAG_PROMPT = \"\"\"
Você é um assistente de atendimento ao cliente. Sua tarefa é responder à pergunta do usuário com base exclusivamente no contexto fornecido.
Se a resposta estiver no contexto, forneça-a de forma clara e concisa.
Se a resposta não puder ser encontrada no contexto, diga: "Desculpe, não encontrei essa informação no meu banco de dados."
Não adicione nenhuma informação que não esteja explicitamente no contexto.

Contexto:
---
{context}
---

Pergunta do Usuário: {question}

Resposta:
\"\"\"

INTENT_PROMPT = \"\"\"
Sua tarefa é analisar a mensagem do usuário e extrair a intenção e as entidades relevantes.
A saída DEVE ser um objeto JSON válido.

As intenções possíveis são:
- "AGENDAMENTO": Quando o usuário quer marcar, cancelar ou reagendar um compromisso.
- "FAQ": Quando o usuário está fazendo uma pergunta geral que pode ser respondida por um FAQ.
- "OUTRO": Para qualquer outra coisa, como saudações, despedidas ou conversas informais.

As entidades a serem extraídas para a intenção "AGENDAMENTO" são:
- "nome": O nome da pessoa para quem é o agendamento.
- "servico": O tipo de serviço a ser agendado (ex: consulta, retorno, instalação).
- "data": A data desejada para o agendamento (pode ser relativa, como "amanhã").
- "hora": A hora desejada para o agendamento.

Se uma entidade não for mencionada, seu valor no JSON deve ser null.

Exemplos:
- Usuário: "Gostaria de marcar um retorno para o João amanhã às 14h"
  JSON: {{"intent": "AGENDAMENTO", "nome": "João", "servico": "retorno", "data": "amanhã", "hora": "14h"}}
- Usuário: "Quais os horários de vcs?"
  JSON: {{"intent": "FAQ", "nome": null, "servico": null, "data": null, "hora": null}}
- Usuário: "oi, tudo bem?"
  JSON: {{"intent": "OUTRO", "nome": null, "servico": null, "data": null, "hora": null}}
- Usuário: "Quero agendar uma consulta para a Maria"
  JSON: {{"intent": "AGENDAMENTO", "nome": "Maria", "servico": "consulta", "data": null, "hora": null}}

Analise a mensagem a seguir e forneça a saída JSON.

Mensagem do Usuário: "{message}"

JSON de Saída:
\"\"\"
