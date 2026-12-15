from contextlib import contextmanager
import hashlib
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Iterator

DB_PATH = Path("vagas.db")

MIGRACOES_COLUNAS: list[tuple[str, str]] = [
    ("projetos_prioritarios", "TEXT DEFAULT ''"),
    ("roteiro_entrevista", "TEXT DEFAULT ''"),
    ("bolsa_ou_salario", "TEXT DEFAULT 'Nao informado'"),
    ("beneficios", "TEXT DEFAULT ''"),
    ("carga_horaria", "TEXT DEFAULT 'Nao informado'"),
    ("red_flags", "TEXT DEFAULT ''"),
    ("data_candidatura", "TEXT DEFAULT ''"),
    ("data_entrevista", "TEXT DEFAULT ''"),
    ("contato_recrutador", "TEXT DEFAULT ''"),
    ("notas", "TEXT DEFAULT ''"),
    ("ultimo_followup", "TEXT DEFAULT ''"),
    ("carta_apresentacao", "TEXT DEFAULT ''"),
    ("email_candidatura", "TEXT DEFAULT ''"),
    ("chat_entrevista", "TEXT DEFAULT '[]'"),
]


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vagas (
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
                projetos_prioritarios TEXT DEFAULT '',
                pontos_fortes TEXT,
                pontos_atencao TEXT,
                mensagem_candidatura TEXT,
                roteiro_entrevista TEXT DEFAULT '',
                texto_original TEXT,
                bolsa_ou_salario TEXT DEFAULT 'Nao informado',
                beneficios TEXT DEFAULT '',
                carga_horaria TEXT DEFAULT 'Nao informado',
                red_flags TEXT DEFAULT '',
                data_candidatura TEXT DEFAULT '',
                data_entrevista TEXT DEFAULT '',
                contato_recrutador TEXT DEFAULT '',
                notas TEXT DEFAULT '',
                ultimo_followup TEXT DEFAULT '',
                carta_apresentacao TEXT DEFAULT '',
                email_candidatura TEXT DEFAULT '',
                chat_entrevista TEXT DEFAULT '[]'
            )
            """
        )
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(vagas)").fetchall()}
        for col_name, col_def in MIGRACOES_COLUNAS:
            if col_name not in cols:
                conn.execute(f"ALTER TABLE vagas ADD COLUMN {col_name} {col_def}")


def gerar_hash(texto: str) -> str:
    normalizado = " ".join(texto.lower().split())
    return hashlib.sha256(normalizado.encode("utf-8")).hexdigest()


def buscar_por_hash(hash_conteudo: str) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM vagas WHERE hash_conteudo = ?", (hash_conteudo,)
        ).fetchone()


def buscar_por_id(vaga_id: int) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM vagas WHERE id = ?", (vaga_id,)).fetchone()


def salvar_vaga(dados: dict) -> int:
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO vagas (
                hash_conteudo, criado_em, status, titulo_vaga, empresa, trilha,
                local_e_modelo, compativel_horario_local, score_aderencia, link,
                resumo_adaptado, palavras_chave_ats, projetos_prioritarios,
                pontos_fortes, pontos_atencao, mensagem_candidatura,
                roteiro_entrevista, texto_original,
                bolsa_ou_salario, beneficios, carga_horaria, red_flags
            ) VALUES (?, ?, 'Nova', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?)
            """,
            (
                dados["hash_conteudo"],
                datetime.now().strftime("%Y-%m-%d %H:%M"),
                dados["titulo_vaga"],
                dados["empresa"],
                dados["trilha"],
                dados["local_e_modelo"],
                1 if dados["compativel_horario_local"] else 0,
                dados["score_aderencia"],
                dados.get("link", "Nao informado"),
                dados.get("resumo_adaptado", ""),
                dados.get("palavras_chave_ats", ""),
                dados.get("projetos_prioritarios", ""),
                dados.get("pontos_fortes", ""),
                dados.get("pontos_atencao", ""),
                dados.get("mensagem_candidatura", ""),
                dados.get("texto_original", ""),
                dados.get("bolsa_ou_salario", "Nao informado"),
                dados.get("beneficios", ""),
                dados.get("carga_horaria", "Nao informado"),
                dados.get("red_flags", ""),
            ),
        )
        return int(cursor.lastrowid)


def listar_vagas() -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM vagas ORDER BY score_aderencia DESC, id DESC"
        ).fetchall()


def atualizar_status(vaga_id: int, novo_status: str) -> None:
    with get_conn() as conn:
        if novo_status == "Candidatado":
            row = conn.execute(
                "SELECT data_candidatura FROM vagas WHERE id = ?", (vaga_id,)
            ).fetchone()
            data_atual = (row["data_candidatura"] if row else "") or ""
            if not data_atual.strip():
                conn.execute(
                    "UPDATE vagas SET status = ?, data_candidatura = ? WHERE id = ?",
                    (novo_status, date.today().isoformat(), vaga_id),
                )
                return
        conn.execute("UPDATE vagas SET status = ? WHERE id = ?", (novo_status, vaga_id))


def atualizar_edicao_pdf(
    vaga_id: int,
    titulo_vaga: str,
    resumo_adaptado: str,
    palavras_chave_ats: str,
    projetos_prioritarios: str,
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE vagas
            SET titulo_vaga = ?, resumo_adaptado = ?, palavras_chave_ats = ?, projetos_prioritarios = ?
            WHERE id = ?
            """,
            (
                titulo_vaga.strip(),
                resumo_adaptado.strip(),
                palavras_chave_ats.strip(),
                projetos_prioritarios.strip(),
                vaga_id,
            ),
        )


def atualizar_acompanhamento(
    vaga_id: int,
    data_candidatura: str,
    data_entrevista: str,
    contato_recrutador: str,
    notas: str,
    ultimo_followup: str | None = None,
) -> None:
    with get_conn() as conn:
        if ultimo_followup is not None:
            conn.execute(
                """
                UPDATE vagas
                SET data_candidatura = ?, data_entrevista = ?, contato_recrutador = ?,
                    notas = ?, ultimo_followup = ?
                WHERE id = ?
                """,
                (
                    data_candidatura.strip(),
                    data_entrevista.strip(),
                    contato_recrutador.strip(),
                    notas.strip(),
                    ultimo_followup.strip(),
                    vaga_id,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE vagas
                SET data_candidatura = ?, data_entrevista = ?, contato_recrutador = ?, notas = ?
                WHERE id = ?
                """,
                (
                    data_candidatura.strip(),
                    data_entrevista.strip(),
                    contato_recrutador.strip(),
                    notas.strip(),
                    vaga_id,
                ),
            )


def registrar_followup(vaga_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE vagas SET ultimo_followup = ? WHERE id = ?",
            (date.today().isoformat(), vaga_id),
        )


def salvar_carta_ou_email(
    vaga_id: int,
    carta: str | None = None,
    email_texto: str | None = None,
) -> None:
    with get_conn() as conn:
        if carta is not None:
            conn.execute(
                "UPDATE vagas SET carta_apresentacao = ? WHERE id = ?", (carta, vaga_id)
            )
        if email_texto is not None:
            conn.execute(
                "UPDATE vagas SET email_candidatura = ? WHERE id = ?", (email_texto, vaga_id)
            )


def salvar_roteiro_entrevista(vaga_id: int, roteiro: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE vagas SET roteiro_entrevista = ? WHERE id = ?", (roteiro, vaga_id))


def salvar_chat_entrevista(vaga_id: int, historico_json: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE vagas SET chat_entrevista = ? WHERE id = ?", (historico_json, vaga_id))


def excluir_vaga(vaga_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM vagas WHERE id = ?", (vaga_id,))


def _parse_data_iso(valor: str) -> date | None:
    texto = (valor or "").strip()
    if not texto:
        return None
    try:
        return date.fromisoformat(texto[:10])
    except ValueError:
        return None


def vagas_pendentes_followup(dias: int = 7, hoje: date | None = None) -> list[dict]:
    ref_hoje = hoje or date.today()
    pendentes: list[dict] = []
    for v in listar_vagas():
        if v["status"] != "Candidatado":
            continue
        data_base = _parse_data_iso(v["ultimo_followup"]) or _parse_data_iso(v["data_candidatura"]) or _parse_data_iso(v["criado_em"])
        if data_base is None:
            continue
        delta = (ref_hoje - data_base).days
        if delta >= dias:
            item = dict(v)
            item["dias_sem_resposta"] = delta
            pendentes.append(item)
    pendentes.sort(key=lambda x: x["dias_sem_resposta"], reverse=True)
    return pendentes


def proximas_entrevistas(hoje: date | None = None) -> list[dict]:
    ref_hoje = hoje or date.today()
    agendadas: list[dict] = []
    for v in listar_vagas():
        if v["status"] == "Descartada":
            continue
        dt_str = (v["data_entrevista"] or "").strip()
        dt = _parse_data_iso(dt_str)
        if dt is not None and dt >= ref_hoje:
            item = dict(v)
            item["dias_ate_entrevista"] = (dt - ref_hoje).days
            agendadas.append(item)
    agendadas.sort(key=lambda x: x["data_entrevista"])
    return agendadas
