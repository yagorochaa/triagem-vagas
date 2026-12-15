from datetime import date, timedelta
import json
import sqlite3
from pathlib import Path
import database


def test_crud_completo_e_fechamento(tmp_db: Path, vaga_payload: dict):
    vid = database.salvar_vaga(vaga_payload)
    assert vid == 1

    encontrada = database.buscar_por_hash(vaga_payload["hash_conteudo"])
    assert encontrada is not None
    assert encontrada["bolsa_ou_salario"] == "R$ 1.500,00"
    assert encontrada["carga_horaria"] == "30h/semana - Manhã"

    database.atualizar_edicao_pdf(
        vid,
        "Estágio Backend Python",
        "Resumo revisado.",
        "Python | FastAPI | PostgreSQL",
        "EcoScan | GameHub",
    )
    atual = database.buscar_por_id(vid)
    assert atual["titulo_vaga"] == "Estágio Backend Python"
    assert atual["resumo_adaptado"] == "Resumo revisado."

    database.salvar_carta_ou_email(vid, carta="Carta teste", email_texto="Assunto: Teste\n\nCorpo")
    database.salvar_roteiro_entrevista(vid, "## Roteiro")
    database.salvar_chat_entrevista(vid, json.dumps([{"role": "interviewer", "content": "Pergunta 1"}]))

    atual = database.buscar_por_id(vid)
    assert atual["carta_apresentacao"] == "Carta teste"
    assert "Assunto: Teste" in atual["email_candidatura"]
    assert atual["roteiro_entrevista"] == "## Roteiro"
    assert len(json.loads(atual["chat_entrevista"])) == 1

    database.excluir_vaga(vid)
    assert database.buscar_por_id(vid) is None


def test_status_candidatado_preenche_data_e_followup(tmp_db: Path, vaga_payload: dict):
    vid = database.salvar_vaga(vaga_payload)
    database.atualizar_status(vid, "Candidatado")
    row = database.buscar_por_id(vid)
    assert row["status"] == "Candidatado"
    assert row["data_candidatura"] == date.today().isoformat()

    # Simula candidatura antiga (10 dias atrás) e entrevista futura (+3 dias)
    antiga = (date.today() - timedelta(days=10)).isoformat()
    futura = (date.today() + timedelta(days=3)).isoformat() + " 14:00"
    database.atualizar_acompanhamento(vid, antiga, futura, "Ana RH", "Aguardando retorno")

    pendentes = database.vagas_pendentes_followup(dias=7)
    assert len(pendentes) == 1
    assert pendentes[0]["dias_sem_resposta"] == 10

    agendadas = database.proximas_entrevistas()
    assert len(agendadas) == 1
    assert agendadas[0]["dias_ate_entrevista"] == 3

    # Após registrar follow-up hoje, não deve mais constar como pendente
    database.registrar_followup(vid)
    assert database.vagas_pendentes_followup(dias=7) == []


def test_migracao_banco_legado(tmp_path: Path, monkeypatch):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.execute(
        """
        CREATE TABLE vagas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hash_conteudo TEXT UNIQUE NOT NULL,
            criado_em TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Nova',
            titulo_vaga TEXT NOT NULL,
            empresa TEXT NOT NULL,
            trilha TEXT NOT NULL,
            local_e_modelo TEXT NOT NULL,
            compativel_horario_local INTEGER NOT NULL,
            score_aderencia INTEGER NOT NULL,
            link TEXT,
            resumo_adaptado TEXT,
            palavras_chave_ats TEXT,
            pontos_fortes TEXT,
            pontos_atencao TEXT,
            mensagem_candidatura TEXT,
            texto_original TEXT
        )
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(database, "DB_PATH", legacy_db)
    database.init_db()

    with database.get_conn() as c:
        cols = {r["name"] for r in c.execute("PRAGMA table_info(vagas)").fetchall()}
    for esperada in ("red_flags", "bolsa_ou_salario", "data_candidatura", "chat_entrevista", "carta_apresentacao"):
        assert esperada in cols
