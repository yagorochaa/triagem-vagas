from __future__ import annotations

import sys
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database
import profile_manager


@pytest.fixture()
def tmp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_vagas.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()
    return db_file


@pytest.fixture()
def tmp_perfil(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> profile_manager.PerfilCandidato:
    perfil_file = tmp_path / "perfil.json"
    txt_file = tmp_path / "curriculo.txt"
    monkeypatch.setattr(profile_manager, "PERFIL_PATH", perfil_file)
    monkeypatch.setattr(profile_manager, "CURRICULO_TXT_PATH", txt_file)
    perfil = profile_manager.perfil_padrao_exemplo()
    profile_manager.salvar_perfil(perfil, path=perfil_file, sincronizar_txt=True)
    return perfil


@pytest.fixture()
def vaga_payload() -> dict:
    return {
        "hash_conteudo": database.gerar_hash("Vaga Estagio Python Belem"),
        "titulo_vaga": "Estágio em Desenvolvimento Python",
        "empresa": "Tech Belém",
        "trilha": "Desenvolvimento",
        "local_e_modelo": "Belém/PA - Híbrido",
        "compativel_horario_local": True,
        "score_aderencia": 88,
        "link": "https://exemplo.com/vagas/1",
        "resumo_adaptado": "Estudante de Ciência da Computação focado em Python e APIs.",
        "palavras_chave_ats": "Python | SQL | Docker | Git",
        "projetos_prioritarios": "ProjetoExemplo",
        "pontos_fortes": "Python | FastAPI | SQLite",
        "pontos_atencao": "AWS | Inglês intermediário",
        "mensagem_candidatura": "Olá! Tenho forte interesse na vaga de estágio Python.",
        "texto_original": "Vaga Estagio Python Belem com FastAPI e Docker.",
        "bolsa_ou_salario": "R$ 1.500,00",
        "beneficios": "VT | VR",
        "carga_horaria": "30h/semana - Manhã",
        "red_flags": "",
    }
