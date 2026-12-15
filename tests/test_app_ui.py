from datetime import date, timedelta
from pathlib import Path
from streamlit.testing.v1 import AppTest

import database

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_renderiza_banco_vazio(tmp_db, tmp_perfil):
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception
    assert len(at.tabs) >= 3


def test_app_renderiza_com_vagas_red_flags_followup_e_filtro(tmp_db, tmp_perfil, vaga_payload):
    v1 = dict(vaga_payload)
    v1["red_flags"] = "Exige 2 anos de experiência para estágio"
    vid1 = database.salvar_vaga(v1)
    database.atualizar_status(vid1, "Candidatado")
    antiga = (date.today() - timedelta(days=9)).isoformat()
    futura = (date.today() + timedelta(days=2)).isoformat() + " 10:00"
    database.atualizar_acompanhamento(vid1, antiga, futura, "Recrutador Teste", "Boa conversa")

    v2 = dict(vaga_payload)
    v2["hash_conteudo"] = database.gerar_hash("Vaga Ciberseguranca Remoto")
    v2["titulo_vaga"] = "Estágio Cibersegurança"
    v2["trilha"] = "Ciberseguranca"
    v2["score_aderencia"] = 42
    database.salvar_vaga(v2)

    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception
    # Banner de próximas entrevistas + alerta de follow-up
    assert any("Próximas entrevistas" in i.value for i in at.info)
    assert any("sem follow-up" in w.value for w in at.warning)
    # 2 vagas visíveis por padrão (score mínimo = 0)
    assert len(at.expander) >= 2
