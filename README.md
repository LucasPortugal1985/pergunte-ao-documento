# 📄 Pergunte ao Documento — Agente de IA em Python

Um assistente que responde perguntas sobre os seus próprios documentos (PDFs).
Você envia um PDF, faz uma pergunta em português, e ele responde com base no
conteúdo do arquivo, mostrando os trechos usados como fonte.

> **Status:** protótipo de portfólio, testado localmente em 26 e 27/12/2026,
> com busca semântica (embeddings + FAISS) validada.
> Ainda não está publicado/deployado.

## Por que este projeto existe

É um projeto de portfólio nível júnior que demonstra, na prática:

- Python e consumo de APIs de IA (Claude, via Anthropic, para as respostas;
  Gemini, via Google, para os embeddings)
- Um fluxo de RAG (retrieval-augmented generation): extração de texto,
  divisão em trechos, busca semântica dos trechos relevantes e resposta
  fundamentada nesses trechos, com as fontes exibidas
- Interface web com Streamlit
- Testes manuais registrados e documentação do que quebrou e foi corrigido

## Como funciona (versão atual)

1. Você envia um PDF na interface.
2. O texto é extraído com `pypdf` e dividido em trechos de até 1.000 caracteres.
3. Cada trecho é transformado em um vetor de significado (embedding) pelo
   modelo `gemini-embedding-001` do Gemini, e os vetores são indexados no
   FAISS. O índice fica guardado na sessão, identificado por um hash do
   documento, para não ser recalculado a cada pergunta.
4. A pergunta também vira um vetor, e o FAISS devolve os 3 trechos mais
   parecidos em significado (similaridade de cosseno) — mesmo que a pergunta
   use palavras diferentes das do documento.
5. Os trechos são enviados ao Claude (`claude-sonnet-5-6`), com a instrução
   de responder em português usando **apenas** esse contexto — e de dizer que
   não encontrou, se a resposta não estiver nele.
6. A resposta aparece na tela, com uma seção expansível mostrando os trechos
   usados como fonte.

## Como rodar (Windows)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
streamlit run app.py
```

Depois, abra o arquivo `.env` e preencha as suas chaves:

```text
ANTHROPIC_API_KEY=sua_chave_aqui
ANTHROPIC_MODEL=claude-sonnet-5-6
GEMINI_API_KEY=sua_chave_aqui
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
```

As chaves ficam só no `.env` (que está no `.gitignore`) — nunca no código nem
no GitHub. O aplicativo abre em `http://localhost:8501`.

## Testes realizados

Testes manuais com um PDF de material de estudo de Algoritmos e Lógica de
Programação (conteúdo sobre instalação das ferramentas, primeiro programa,
tipos de dados, variáveis e operadores em C).

| # | Data | Pergunta | Resultado esperado | Resultado obtido |
|---|------|----------|--------------------|------------------|
| 1 | 26/12/2026 | "Quando foi criada a Linguagem C?" | A informação não está no material; o app deve admitir isso em vez de inventar | ✅ Respondeu que não encontrou a informação no contexto e resumiu do que o material trata |
| 2 | 26/12/2026 | "Quais tipos de dados o material apresenta?" | Tabela VisualG → C presente no material | ✅ Respondeu com `int` (`%d`/`%i`), `double` (`%lf`), `char` (`%c`), `char[]` (`%s`), valor lógico como `int` e as variações `long int`, `long long int` e `float`, batendo com os trechos-fonte exibidos |
| 3 | 27/12/2026 | "Quais tipo de dados o material apresenta?" (já com busca semântica) | Mesma tabela do teste 2, agora recuperada por embeddings + FAISS | ✅ Respondeu com a tabela e as fontes apontaram para o trecho "TIPOS DE DADOS E VARIÁVEIS" |
| 4 | 27/12/2026 | "Como eu guardo um nome no programa?" (pergunta parafraseada, sem as palavras do PDF) | Encontrar o trecho sobre `char[]` / vetor de char pelo significado, não por palavra-chave | ✅ Respondeu que um nome é texto e se guarda em vetor de char (`char nome1[50];`), com leitura via `ler_texto`/`fgets`; as fontes incluíram a tabela de tipos (`char[]`, exemplo `"Maria"`) e o exemplo de leitura de nomes |

O teste 1 valida que o modelo respeita o contexto (não responde com
conhecimento geral). Os testes 2 e 3 validam a resposta positiva e a
conferência das fontes. O teste 4 valida a busca semântica: a pergunta não
contém as palavras do trecho certo e, mesmo assim, ele foi recuperado.

### Erros encontrados e corrigidos durante os testes

1. **Modelo aposentado** — a primeira chamada falhou com
   `404 model: claude-sonnet-4-5 was not found. It was retired on 2026-11-30`.
   Correção: trocar `ANTHROPIC_MODEL` no `.env` para `claude-sonnet-5-6` e
   aumentar `max_tokens` de 1024 para 4096 (o raciocínio interno do modelo
   novo consome parte desse limite).
2. **Bloco de raciocínio na resposta** — com o modelo novo, a leitura da
   resposta falhou com
   `AttributeError: 'ThinkingBlock' object has no attribute 'text'`, porque a
   resposta passou a vir com um bloco de raciocínio antes do bloco de texto, e
   o código lia sempre o primeiro bloco (`resposta.content[0].text`).
   Correção: juntar apenas os blocos cujo tipo é texto:

   ```python
   return "".join(
       bloco.text
       for bloco in resposta.content
       if getattr(bloco, "type", None) == "text"
   )
   ```

3. **Embeddings sem créditos** — a primeira versão da busca semântica usava
   embeddings da OpenAI (`text-embedding-3-small`) e falhou ao montar o
   índice com `openai.RateLimitError: 429 - You have no credits remaining`,
   porque a conta de API da OpenAI estava sem saldo (assinatura de chat e
   créditos de API são contas separadas). Correção: trocar apenas a função
   `gerar_embeddings` para o Gemini (`gemini-embedding-001`, via REST com
   `urllib`, sem biblioteca nova); o FAISS, a busca e a resposta do Claude
   não mudaram. Os testes 3 e 4 validaram a troca.

## Limitações atuais

- Não lê PDFs escaneados (sem OCR); o PDF precisa ter texto selecionável.
- Os trechos têm tamanho fixo (1.000 caracteres) e podem cortar frases.
- As fontes mostram os trechos, mas ainda sem o número da página; entre os
  3 trechos recuperados pode vir um menos relevante.
- Roda só localmente e depende de créditos na API da Anthropic para as
  respostas (os embeddings usam o nível gratuito do Gemini).

## Roadmap

- [x] Passo 1 — Setup: ambiente, dependências e chaves das APIs
- [x] Passo 2 — Upload do PDF e extração de texto
- [x] Passo 3 — Trechos + embeddings + busca semântica (FAISS)
      *(validado em 27/12/2026 com pergunta parafraseada sobre `char[]`)*
- [x] Passo 4 — Resposta do LLM com fontes citadas
- [ ] Passo 5 — Interface no Streamlit e deploy gratuito
      *(interface pronta e testada localmente; deploy pendente)*
- [ ] Passo 6 — README com demonstração, prints e avaliação
      *(testes registrados; prints/demonstração pendentes)*

## Estrutura

```
agente-ia-python/
├── app.py            # interface Streamlit + fluxo principal
├── requirements.txt  # dependências
├── .env.example      # modelo das variáveis de ambiente
└── .gitignore
```
