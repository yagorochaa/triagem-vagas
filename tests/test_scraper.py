from unittest.mock import MagicMock, patch
import pytest
import scraper


def test_validar_url_rejeita_locais_e_privados():
    with pytest.raises(ValueError):
        scraper.validar_url_publica("http://localhost:8000/vaga")
    with pytest.raises(ValueError):
        scraper.validar_url_publica("http://127.0.0.1/vaga")
    with pytest.raises(ValueError):
        scraper.validar_url_publica("http://192.168.1.10/vaga")
    assert scraper.validar_url_publica("empresa.gupy.io/jobs/123") == "https://empresa.gupy.io/jobs/123"


def test_extrair_vaga_jsonld():
    html = """
    <html><head>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "JobPosting",
      "title": "Estágio em Engenharia de Software",
      "hiringOrganization": {"@type": "Organization", "name": "Amazônia Tech"},
      "jobLocationType": "TELECOMMUTE",
      "employmentType": "INTERN",
      "baseSalary": {"currency": "BRL", "value": {"value": 1800}},
      "description": "<p>Buscamos estudante de Ciência da Computação com conhecimento em Python, SQL, Git e Docker para atuar em APIs REST.</p>"
    }
    </script>
    </head><body></body></html>
    """
    res = scraper.extrair_vaga_de_html(html, "https://exemplo.com/vagas/1")
    assert res.origem == "json-ld"
    assert res.titulo_detectado == "Estágio em Engenharia de Software"
    assert "Amazônia Tech" in res.texto
    assert "Remoto" in res.texto
    assert "BRL 1800" in res.texto


def test_extrair_vaga_html_fallback():
    html = """
    <html><head><title>Estágio TI - Empresa X</title></head>
    <body>
      <nav>Menu irrelevante</nav>
      <main>
        <h1>Estágio em Suporte e Redes</h1>
        <p>Requisitos: cursando Ciência da Computação ou Sistemas de Informação, conhecimento em Windows, Linux, manutenção de computadores e suporte técnico ao usuário em Belém/PA.</p>
      </main>
    </body></html>
    """
    res = scraper.extrair_vaga_de_html(html, "https://exemplo.com/suporte")
    assert res.origem == "html"
    assert "Menu irrelevante" not in res.texto
    assert "Estágio em Suporte e Redes" in res.texto


def test_extrair_vaga_detecta_authwall():
    html = "<html><head><title>Sign in to view | LinkedIn</title></head><body><p>Join LinkedIn authwall</p></body></html>"
    with pytest.raises(RuntimeError, match="exige login"):
        scraper.extrair_vaga_de_html(html, "https://www.linkedin.com/jobs/view/123")


def test_extrair_vaga_por_url_http_403():
    fake_resp = MagicMock()
    fake_resp.status_code = 403
    with patch("scraper.requests.get", return_value=fake_resp):
        with pytest.raises(RuntimeError, match="HTTP 403"):
            scraper.extrair_vaga_por_url("https://exemplo.com/bloqueado")
