import warnings
import engine
import pdf_builder
import profile_manager


def test_pdf_pt_sem_warnings_e_com_unicode(tmp_perfil: profile_manager.PerfilCandidato):
    vaga = {
        "titulo_vaga": "Estágio Full Stack — Python & React com título bem longo para testar quebra de linha",
        "resumo_adaptado": "Resumo com emoji 🎯, aspas “curvas” e reticências…",
        "palavras_chave_ats": "Python | FastAPI | Docker | Git",
        "projetos_prioritarios": "ProjetoExemplo",
    }
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        pdf_bytes = pdf_builder.gerar_curriculo_pdf_bytes(vaga, perfil=tmp_perfil, idioma="PT")
        fpdf_warns = [w for w in caught if "fpdf" in str(w.filename).lower() or "pdf_builder" in str(w.filename).lower()]
        assert not fpdf_warns
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1500


def test_pdf_en_com_traducao(tmp_perfil: profile_manager.PerfilCandidato):
    trad = engine.CurriculoTraduzidoEN(
        objetivo="Software Engineering Intern",
        resumo_adaptado="Computer Science student experienced with Python, REST APIs, and Docker.",
        palavras_chave_ats="Python | FastAPI | Docker",
        experiencias=[
            engine.ExperienciaEN(
                empresa="Empresa Exemplo Ltda",
                local="Sao Paulo, Brazil",
                cargo="IT Intern",
                periodo="Jan/2026 - Present",
                atividades=["Provided technical support and automated internal workflows with Python."],
            )
        ],
        formacoes=[
            engine.FormacaoEN(
                instituicao="Universidade Exemplo",
                local="Sao Paulo, Brazil",
                curso="B.S. in Computer Science",
                detalhes="2024 - 2028 (Evening)",
            )
        ],
        projetos=[
            engine.ProjetoEN(
                id="ProjetoExemplo",
                titulo="ProjetoExemplo - Web Management System",
                stack="Python, FastAPI, PostgreSQL, Docker",
                descricao="Containerized web app with JWT auth and REST API.",
            )
        ],
        linguagens_frameworks="Python, TypeScript, React, FastAPI",
        bancos_cloud_infra="PostgreSQL, Docker, Linux, Git",
        seguranca="JWT authentication and security fundamentals",
        cursos="Python Bootcamp (60h)",
        idiomas="Portuguese (Native) | English (Intermediate)",
        adicionais="Available morning and afternoon shifts.",
    )
    perfil_en, vaga_en = pdf_builder.aplicar_traducao_en(tmp_perfil, trad, {"projetos_prioritarios": "ProjetoExemplo"})
    pdf_en = pdf_builder.gerar_curriculo_pdf_bytes(vaga_en, perfil=perfil_en, idioma="EN")
    assert pdf_en.startswith(b"%PDF-")
    assert len(pdf_en) > 1500


def test_preview_html_escapa_xss(tmp_perfil: profile_manager.PerfilCandidato):
    html_out = pdf_builder.gerar_preview_html_curriculo(
        {"titulo_vaga": "<script>alert(1)</script> Dev"},
        perfil=tmp_perfil,
    )
    assert "<script>alert(1)</script>" not in html_out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_out
