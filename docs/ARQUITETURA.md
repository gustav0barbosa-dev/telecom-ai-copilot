# Especificação técnica

## Caminho de uma pergunta

1. `api/chat.py` confere o limite de mensagens e o dono da conversa.
2. `ai/guard.py` oculta dados pessoais.
3. `ai/classifier.py` escolhe a categoria (TF-IDF + regressão logística).
4. `ai/diagnosis.py` extrai os fatos já ditos e lista o que falta perguntar.
5. `rag/retrieval.py` busca os 4 melhores trechos.
6. `ai/copilot.py` recusa se não há evidência; senão gera a resposta e confere as citações.
7. Pergunta, resposta e métricas são gravadas na mesma transação.

## Estrutura

```
backend/app/
  api/         rotas: auth, chat, admin
  rag/         extraction, chunking, embeddings, ingestion, retrieval
  ai/          guard, classifier, diagnosis, prompts, llm, copilot
  schema.sql   estrutura do banco
  setup.py     cria tabelas, administrador e base inicial
backend/knowledge/  documentos sintéticos
backend/eval/       perguntas de teste e script de avaliação
backend/tests/      testes automatizados
frontend/src/       Desk (atendimento), Admin, Answer, api
```

## API

| Método | Rota | Acesso |
|---|---|---|
| POST | `/api/auth/login` | público |
| GET | `/api/auth/me` | autenticado |
| POST | `/api/users` | admin |
| POST | `/api/chat` | autenticado |
| GET | `/api/conversations` | autenticado, só as próprias |
| GET, DELETE | `/api/conversations/{id}` | autenticado, só as próprias |
| PUT | `/api/messages/{id}/feedback` | autenticado, só as próprias |
| GET, POST | `/api/documents` | admin |
| DELETE | `/api/documents/{id}` | admin |
| GET | `/api/metrics` | admin |
| GET | `/api/health` | público |

## Decisões

**RAG escrito à mão, sem LangChain ou LlamaIndex.** São poucas centenas de linhas e cada etapa pode ser testada e explicada. Um framework passa a compensar com muitas fontes ou fluxos.

**PostgreSQL para tudo.** Vetores, texto e dados da aplicação no mesmo banco: uma transação, um backup. Um banco vetorial dedicado só faria sentido em volume muito maior.

**Busca híbrida com RRF.** A busca vetorial entende paráfrases; a textual acerta siglas como LOS, APN e CGNAT. O Reciprocal Rank Fusion combina as posições, sem precisar comparar cosseno com `ts_rank`.

**Fragmento = seção do documento.** Um procedimento não é cortado no meio. Só seções acima de 1200 caracteres são divididas.

**Classificação e diagnóstico sem LLM.** São previsíveis, testáveis, rápidos e sem custo. O modelo generativo entra só para redigir.

**Citação verificada em código.** O prompt pede fontes, mas é o código que confere. Isso garante que a fonte existe, não que a frase está fiel a ela; medir fidelidade é a etapa 2 do roteiro.

**Indicador de correspondência.** É uma heurística sobre similaridade e classificação, não a probabilidade de a resposta estar certa.

**Sem agentes, por enquanto.** O fluxo é fixo e conhecido. Agentes só entram se a avaliação mostrar casos que o fluxo fixo não resolve.

## Resultados medidos

49 perguntas com resposta na base e 10 fora dela, com `EMBEDDING_PROVIDER=hash` e `MIN_SIMILARITY=0.2`:

| Busca | Acerto na 1ª | Acerto nas 4 primeiras | MRR |
|---|---|---|---|
| Textual | 53% | 80% | 0,64 |
| Vetorial (hash) | 39% | 57% | 0,47 |
| Híbrida | 51% | 73% | 0,59 |

- Classificação: 76% nas perguntas de teste, 57% em validação cruzada.
- Recusou sem precisar 15 de 49; não respondeu nenhuma das 10 que devia recusar.

Este é o **ponto de partida, não o resultado do projeto**. O provedor `hash` compara pedaços de palavras e não entende sinônimos: por isso a híbrida perde para a textual. Falta repetir a medição com o modelo multilíngue e preencher uma segunda tabela.

As perguntas e os documentos foram escritos juntos, o que favorece o sistema. Perguntas escritas por outras pessoas dão uma medida mais justa.

## Limitações conhecidas

- `MIN_SIMILARITY=0.35` é um valor inicial para o modelo multilíngue, ainda não calibrado.
- O modelo de embeddings padrão lê só o início de textos longos. Se seções grandes não forem encontradas, reduza `MAX_CHARS` em `chunking.py` e recarregue a base.
- A máscara de dados não reconhece nomes nem endereços.
- O filtro de documentos maliciosos pega padrões óbvios. A defesa principal é a separação entre instruções e dados e o fato de o modelo não executar ações.
- O bloqueio de login fica em memória: com mais de um processo, precisa ir para o banco ou Redis.
- A estrutura do banco não tem migrações. Antes de alterar tabelas com dados, adote Alembic.

## Roteiro

1. **Embeddings reais.** Rodar a avaliação com `fastembed`, calibrar o limiar e registrar os números.
2. **LLM e fidelidade.** Ligar um modelo, comparar com e sem RAG e medir Faithfulness (Ragas ou revisão manual de uma amostra).
3. **Avaliação maior.** Chegar a 100 perguntas, parte escrita por outras pessoas, e separar um conjunto que não é usado para ajustes.
4. **Classificador.** Acrescentar exemplos em `training_data.py`; hoje são cerca de 16 por categoria.
5. **Reranking.** Comparar textual, híbrida e híbrida com reranker, em qualidade e latência.
6. **Agentes.** Só se a etapa 3 mostrar casos que o fluxo fixo não resolve.
7. **Publicação.** Deploy, vídeo de demonstração e rastreamento com Langfuse.
