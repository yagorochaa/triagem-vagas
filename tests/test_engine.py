import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import engine
import profile_manager


def _mock_client_com_texto(texto_resposta: str):
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = SimpleNamespace(text=texto_resposta)
    return fake_client


def test_extrair_link():
    assert engine.extrair_link("Veja em https://empresa.gupy.io/jobs/42 agora") == "https://empresa.gupy.io/jobs/42"
    assert engine.extrair_link("sem link", "https://manual.com") == "https://manual.com"
    assert engine.extrair_link("sem link") == "Nao informado"


def test_analisar_com_ia_com_red_flags(tmp_perfil: profile_manager.PerfilCandidato):
    fake_json = json.dumps({
        "titulo_vaga": "Estágio Dev Python",
        "empresa": "Empresa Teste",
        "trilha": "Desenvolvimento",
        "local_e_modelo": "Remoto",
        "compativel_horario_local": True,
        "score_aderencia": 87,
        "bolsa_ou_salario": "R$ 1.600,00",
        "carga_horaria": "30h/semana",
        "beneficios": ["VT", "VR"],
        "red_flags": ["Exige 2 anos de experiência para estágio"],
        "resumo_adaptado": "Resumo sob medida.",
        "palavras_chave_ats": ["Python", "FastAPI", "Docker"],
        "projetos_prioritarios": ["ProjetoExemplo"],
        "pontos_fortes": ["Python", "Docker"],
        "pontos_atencao": ["AWS"],
        "mensagem_candidatura": "Olá! Tenho interesse na vaga.",
    })
    fake_client = _mock_client_com_texto(fake_json)

    with patch("engine._get_client_e_modelo", return_value=(fake_client, "gemini-3.5-flash-lite")):
        res = engine.analisar_com_ia("Vaga Python remota", perfil=tmp_perfil)

    assert res.score_aderencia == 87
    assert res.bolsa_ou_salario == "R$ 1.600,00"
    assert len(res.red_flags) == 1


def test_funcoes_textuais_e_entrevista_interativa(tmp_perfil: profile_manager.PerfilCandidato):
    fake_client = _mock_client_com_texto("Resposta gerada pela IA")
    with patch("engine._get_client_e_modelo", return_value=(fake_client, "gemini-3.5-flash-lite")):
        assert engine.responder_pergunta_formulario("vaga", "pergunta", perfil=tmp_perfil) == "Resposta gerada pela IA"
        assert engine.gerar_roteiro_entrevista("vaga", perfil=tmp_perfil) == "Resposta gerada pela IA"
        assert engine.gerar_mensagem_followup({"titulo_vaga": "Dev", "empresa": "X"}, 8, perfil=tmp_perfil) == "Resposta gerada pela IA"
        assert engine.gerar_carta_apresentacao("vaga", idioma="EN", perfil=tmp_perfil) == "Resposta gerada pela IA"
        assert engine.gerar_email_candidatura("vaga", idioma="PT", perfil=tmp_perfil) == "Resposta gerada pela IA"
        assert engine.iniciar_entrevista_interativa("vaga", perfil=tmp_perfil) == "Resposta gerada pela IA"
        assert engine.analisar_gaps_em_lote([{"titulo_vaga": "Dev", "score_aderencia": 80}], perfil=tmp_perfil) == "Resposta gerada pela IA"

    aval_json = json.dumps({
        "nota": 8,
        "pontos_positivos": ["Explicou bem a arquitetura JWT"],
        "pontos_melhoria": ["Citar métricas de impacto"],
        "resposta_modelo": "No ProjetoExemplo implementei autenticação JWT...",
        "proxima_pergunta": "Como você lidaria com queries lentas no PostgreSQL?",
    })
    fake_client_aval = _mock_client_com_texto(aval_json)
    with patch("engine._get_client_e_modelo", return_value=(fake_client_aval, "gemini-3.5-flash-lite")):
        aval = engine.avaliar_resposta_entrevista(
            "vaga", [{"role": "interviewer", "content": "Fale do seu projeto"}], "Fiz com FastAPI", perfil=tmp_perfil
        )
    assert aval.nota == 8
    assert "PostgreSQL" in aval.proxima_pergunta


def test_fallback_automatico_em_503(tmp_perfil: profile_manager.PerfilCandidato):
    chamados = []

    def fake_generate_content(model, contents, config):
        chamados.append(model)
        if model == "gemini-3.5-flash-lite":
            raise RuntimeError("503 UNAVAILABLE: Este modelo está atualmente com alta demanda.")
        return SimpleNamespace(text="Resposta via modelo reserva")

    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = fake_generate_content

    with patch("engine._get_client_e_modelo", return_value=(fake_client, "gemini-3.5-flash-lite")), patch(
        "engine.time.sleep"
    ):
        resp = engine.responder_pergunta_formulario("vaga", "pergunta", perfil=tmp_perfil)

    assert resp == "Resposta via modelo reserva"
    assert "gemini-3.5-flash-lite" in chamados
    assert "gemini-3.5-flash" in chamados
