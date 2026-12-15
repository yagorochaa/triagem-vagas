from unittest.mock import patch
from fastapi.testclient import TestClient

import api
import engine
import scraper


def _analise_fake() -> engine.AnaliseProfissionalVaga:
    return engine.AnaliseProfissionalVaga(
        titulo_vaga="Estágio em Python",
        empresa="Empresa API",
        trilha="Desenvolvimento",
        local_e_modelo="Remoto",
        compativel_horario_local=True,
        score_aderencia=91,
        bolsa_ou_salario="R$ 1.800",
        carga_horaria="30h/sem",
        beneficios=["VR"],
        red_flags=[],
        resumo_adaptado="Resumo adaptado.",
        palavras_chave_ats=["Python", "FastAPI"],
        projetos_prioritarios=["ProjetoExemplo"],
        pontos_fortes=["Python"],
        pontos_atencao=["AWS"],
        mensagem_candidatura="Olá!",
    )


def test_endpoints_api(tmp_db, tmp_perfil):
    client = TestClient(api.app)

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"
    assert r_health.json()["total_vagas"] == 0

    with patch("api.analisar_com_ia", return_value=_analise_fake()):
        r_create = client.post(
            "/vagas",
            json={
                "texto": "Vaga de estágio em desenvolvimento Python e FastAPI 100% remoto com bolsa.",
                "link": "https://exemplo.com/vaga/1",
            },
        )
        assert r_create.status_code == 201
        body = r_create.json()
        assert body["status"] == "created"
        assert body["score_aderencia"] == 91
        vaga_id = body["id"]

        # Deduplicação no segundo POST igual
        r_dup = client.post(
            "/vagas",
            json={
                "texto": "Vaga de estágio em desenvolvimento Python e FastAPI 100% remoto com bolsa.",
                "link": "https://exemplo.com/vaga/1",
            },
        )
        assert r_dup.status_code == 201
        assert r_dup.json()["status"] == "duplicate"

    r_list = client.get("/vagas")
    assert r_list.status_code == 200
    assert len(r_list.json()) == 1

    r_patch = client.patch(f"/vagas/{vaga_id}/status", json={"status": "Candidatado"})
    assert r_patch.status_code == 200
    assert r_patch.json()["status"] == "Candidatado"

    r_404 = client.patch("/vagas/9999/status", json={"status": "Entrevista"})
    assert r_404.status_code == 404


def test_endpoint_post_vaga_url(tmp_db, tmp_perfil):
    client = TestClient(api.app)
    fake_scrape = scraper.ResultadoScraping(
        url="https://exemplo.com/vaga-url",
        titulo_detectado="Estágio Python",
        texto="Vaga de estágio em Python extraída por URL com requisitos completos.",
        origem="json-ld",
    )
    with patch("api.extrair_vaga_por_url", return_value=fake_scrape), patch(
        "api.analisar_com_ia", return_value=_analise_fake()
    ):
        r = client.post("/vagas/url", json={"url": "https://exemplo.com/vaga-url"})
    assert r.status_code == 201
    assert r.json()["status"] == "created"
