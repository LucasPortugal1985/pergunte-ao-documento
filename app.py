"""Pergunte ao Documento — agente de IA em Python.

Envie um PDF, faça uma pergunta e receba uma resposta baseada no conteúdo
do arquivo, com os trechos usados como fonte.

Para rodar: streamlit run app.py
"""

import os
import faiss
import numpy as np
import streamlit as st
import hashlib
from dotenv import load_dotenv

load_dotenv()


# ---------------------------------------------------------------------------
# Passo 2 — extrair o texto do PDF
# ---------------------------------------------------------------------------
def extrair_texto(arquivo_pdf):
    """Lê um PDF enviado pelo usuário e devolve todo o texto."""
    from pypdf import PdfReader

    leitor = PdfReader(arquivo_pdf)
    paginas = [pagina.extract_text() or "" for pagina in leitor.pages]
    return "\n".join(paginas)


# ---------------------------------------------------------------------------
# Passo 3 — dividir em trechos e buscar os mais relevantes
# ---------------------------------------------------------------------------
def dividir_em_trechos(texto, tamanho=1000):
    """Corta o texto em pedaços menores para a busca funcionar melhor."""
    return [texto[i : i + tamanho] for i in range(0, len(texto), tamanho)]

def gerar_embeddings(textos):
    """Transforma uma lista de textos em vetores de significado (embeddings)."""
    import json
    import urllib.error
    import urllib.request

    chave = os.getenv("GEMINI_API_KEY")
    modelo = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{modelo}:batchEmbedContents"
    )
    vetores = []
    for inicio in range(0, len(textos), 100):
        lote = textos[inicio: inicio + 100]
        corpo = {
            "requests": [
                {
                    "model": f"models/{modelo}",
                    "content": {"parts": [{"text": texto}]},
                    "outputDimensionality": 768,
                }
                for texto in lote
            ]
        }
        requisicao = urllib.request.Request(
            url,
            data=json.dumps(corpo).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": chave,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(requisicao) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
        except urllib.error.HTTPError as erro:
            detalhe = erro.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Erro do Gemini ({erro.code}): {detalhe}") from erro
        vetores.extend(item["values"] for item in dados["embeddings"])
    return np.array(vetores, dtype="float32")
def construir_indice(trechos):
    """Cria o índice FAISS com os embeddings de todos os trechos."""
    vetores = gerar_embeddings(trechos)
    faiss.normalize_L2(vetores)
    indice = faiss.IndexFlatIP(vetores.shape[1])
    indice.add(vetores)
    return indice
def buscar_trechos(pergunta, trechos, indice, quantidade=3):
    """Devolve os trechos mais parecidos em significado com a pergunta."""
    vetor_pergunta = gerar_embeddings([pergunta])
    faiss.normalize_L2(vetor_pergunta)
    quantidade = min(quantidade, len(trechos))
    _similaridades, posicoes = indice.search(vetor_pergunta, quantidade)
    return [trechos[posicao] for posicao in posicoes[0] if posicao != -1]


# ---------------------------------------------------------------------------
# Passo 4 — pedir a resposta ao LLM usando só os trechos encontrados
# ---------------------------------------------------------------------------
def responder(pergunta, trechos):
    """Envia pergunta + trechos ao Claude e devolve a resposta."""
    from anthropic import Anthropic

    cliente = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    contexto = "\n---\n".join(trechos)
    resposta = cliente.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
        max_tokens=4096,
        system=(
            "Responda em português, usando APENAS o contexto abaixo. "
            "Se a resposta não estiver no contexto, diga que não encontrou."
        ),
        messages=[
            {
                "role": "user",
                "content": f"Contexto:\n{contexto}\n\nPergunta: {pergunta}",
            }
        ],
    )
    return "".join(
    bloco.text
    for bloco in resposta.content
    if getattr(bloco, "type", None) == "text"
)


# ---------------------------------------------------------------------------
# Passo 5 — interface
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Pergunte ao documento", page_icon="📄")
st.title("📄 Pergunte ao documento")
st.write("Envie um PDF e faça perguntas sobre o conteúdo dele.")

arquivo = st.file_uploader("Escolha um PDF", type=["pdf"])

if arquivo:
    texto = extrair_texto(arquivo)
    trechos = dividir_em_trechos(texto)
    st.success(f"Documento carregado: {len(trechos)} trechos prontos para consulta.")
    assinatura = hashlib.md5(texto.encode()).hexdigest()
    if st.session_state.get("assinatura_documento") != assinatura:
        with st.spinner("Preparando a busca no documento..."):
            st.session_state["indice"] = construir_indice(trechos)
            st.session_state["assinatura_documento"] = assinatura
    indice = st.session_state["indice"]
    pergunta = st.text_input("Sua pergunta:")
    if pergunta:
        relevantes = buscar_trechos(pergunta, trechos, indice)
        with st.spinner("Pensando..."):
            resposta = responder(pergunta, relevantes)
        st.markdown(resposta)
        with st.expander("Trechos usados como fonte"):
            for trecho in relevantes:
                st.write(trecho)
                st.divider()
