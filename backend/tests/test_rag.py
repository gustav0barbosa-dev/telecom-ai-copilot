import io

import pytest
from docx import Document as Docx

from app.rag.chunking import chunk_sections
from app.rag.extraction import ExtractionError, Section, extract
from app.rag.retrieval import query_terms, search


def test_markdown_vira_secoes_com_titulo():
    title, sections = extract("guia.md", b"# Guia\n\n## A\n\num\n\n## B\n\ndois\n")
    assert title == "Guia"
    assert [(s.title, s.text) for s in sections] == [("A", "um"), ("B", "dois")]


def test_docx_usa_os_titulos_como_secoes():
    docx = Docx()
    docx.add_heading("Reinício", 1)
    docx.add_paragraph("Desligue por 30 segundos.")
    buffer = io.BytesIO()
    docx.save(buffer)
    title, sections = extract("manual_modem.docx", buffer.getvalue())
    assert title == "Manual modem"
    assert sections == [Section("Reinício", "Desligue por 30 segundos.")]


@pytest.mark.parametrize(
    "name, data",
    [("a.exe", b"x"), ("a.pdf", b"nao e pdf"), ("a.txt", b"\xff\xfe\xfa"), ("a.txt", b"  ")],
)
def test_arquivos_invalidos_geram_erro_claro(name, data):
    with pytest.raises(ExtractionError):
        extract(name, data)


def test_chunking_respeita_limite_e_nao_perde_conteudo():
    lines = [f"{i}. Passo numero {i} do procedimento." for i in range(60)]
    chunks = chunk_sections([Section("S", "\n".join(lines))], max_chars=300)
    assert len(chunks) > 1
    assert all(len(c.content) <= 300 for c in chunks)
    joined = "\n".join(c.content for c in chunks)
    assert all(line in joined for line in lines)
    # A última linha de um fragmento abre o seguinte.
    assert chunks[1].content.startswith(chunks[0].content.split("\n")[-1])


def test_chunking_divide_linha_gigante():
    chunks = chunk_sections([Section("S", "x" * 1000)], max_chars=300)
    assert all(len(c.content) <= 300 for c in chunks)
    assert sum(len(c.content) for c in chunks) == 1000


def test_busca_textual_ignora_acentos(db):
    with_accent = search(db, "configuração padrão de fábrica", "textual")
    without = search(db, "configuracao padrao de fabrica", "textual")
    assert with_accent[0].section == "Restaurar o padrão de fábrica"
    assert [h.chunk_id for h in with_accent] == [h.chunk_id for h in without]


@pytest.mark.parametrize("query", ["' | & !:* ()", "???", "a", "'; DROP TABLE users; --"])
def test_busca_aceita_qualquer_texto(db, query):
    search(db, query)


def test_termos_da_consulta_descartam_palavras_vazias():
    assert query_terms("A luz LOS está vermelha") == ["luz", "los", "vermelha"]


@pytest.mark.parametrize(
    "question, section",
    [
        ("a luz LOS está vermelha", "Luz LOS vermelha"),
        ("como configurar a APN", "Configurar a APN"),
        ("como ativar o eSIM", "Ativar eSIM"),
    ],
)
def test_busca_hibrida_encontra_o_procedimento(db, question, section):
    assert search(db, question)[0].section == section
