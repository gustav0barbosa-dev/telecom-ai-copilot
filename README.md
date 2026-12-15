# Telecom AI Copilot

Assistente para atendentes de suporte de telecomunicações. Recebe o relato do cliente, classifica o problema, aponta o que falta perguntar e mostra o procedimento, sempre com a fonte.

O sistema recomenda; quem decide é o atendente. A base de conhecimento é sintética e não usa informação interna de nenhuma operadora.

**Stack:** FastAPI, PostgreSQL 16 + pgvector, React + TypeScript, scikit-learn, FastEmbed, Docker.

## O que faz

- Busca híbrida (vetorial + textual em português) sobre os documentos.
- Resposta com citação verificada. Se o modelo não cita uma fonte válida, a resposta dele é descartada e aparece o trecho do documento.
- Recusa perguntas sem evidência na base ou fora do escopo, sem gastar tokens.
- Oculta CPF, CNPJ, telefone, e-mail, cartão e CEP antes de gravar ou enviar ao modelo.
- Conversas isoladas por usuário, perfis de atendente e administrador, limite de mensagens.
- Painel com latência, tokens, custo, taxa de resposta e avaliação dos atendentes.

## Rodar com Docker

Comandos para o CMD do Windows.

```bat
copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Abra o `.env` e preencha `POSTGRES_PASSWORD`, `JWT_SECRET` (o valor gerado acima) e `ADMIN_PASSWORD`. Depois:

```bat
docker compose up --build
```

- Aplicação: http://localhost:3000
- API (Swagger): http://localhost:8000/docs

Entre com o `ADMIN_EMAIL` e o `ADMIN_PASSWORD` do `.env`. A primeira subida baixa o modelo de embeddings (cerca de 220 MB).

## Rodar para desenvolver

Use a mesma senha em `POSTGRES_PASSWORD` e dentro de `DATABASE_URL`.

```bat
docker compose up -d db
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements-dev.txt
python -m app.setup
uvicorn app.main:app --reload
```

Em outro terminal:

```bat
cd frontend
npm install
npm run dev
```

Abra http://localhost:5173.

## Ligar um modelo de linguagem

Sem modelo (`LLM_PROVIDER=none`) o sistema já funciona e responde com o trecho do documento. Para respostas redigidas, use qualquer API no formato `/chat/completions`. Exemplo gratuito com Ollama:

```
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_MODEL=llama3.1:8b
```

Para APIs pagas, preencha também `LLM_API_KEY` e os preços, e defina um limite de gasto no painel do provedor.

## Testes e avaliação

```bat
docker compose exec db createdb -U copilot copilot_test
cd backend
set TEST_DATABASE_URL=postgresql+psycopg://copilot:SUA_SENHA@localhost:5432/copilot_test
pytest
python -m eval.run_eval
```

O banco `_test` é apagado a cada execução. A avaliação usa o banco principal, só para leitura.

Arquitetura, decisões e roteiro: [docs/ARQUITETURA.md](docs/ARQUITETURA.md).
