from pathlib import Path
import profile_manager


def test_carregar_perfil_real_e_exemplo():
    root = Path(__file__).resolve().parent.parent
    exemplo = profile_manager.carregar_perfil(root / "perfil.example.json")
    assert exemplo.nome
    assert len(exemplo.projetos) >= 1
    assert len(exemplo.experiencias) >= 1


def test_salvar_sincroniza_curriculo_txt(tmp_path: Path, monkeypatch):
    perfil_path = tmp_path / "perfil.json"
    txt_path = tmp_path / "curriculo.txt"
    monkeypatch.setattr(profile_manager, "PERFIL_PATH", perfil_path)
    monkeypatch.setattr(profile_manager, "CURRICULO_TXT_PATH", txt_path)

    perfil = profile_manager.perfil_padrao_exemplo()
    perfil.nome = "Maria Silva Souza"
    profile_manager.salvar_perfil(perfil)

    assert perfil_path.exists()
    assert txt_path.exists()
    conteudo_txt = txt_path.read_text(encoding="utf-8")
    assert "MARIA SILVA SOUZA" in conteudo_txt
    assert "ProjetoExemplo" in conteudo_txt

    recarregado = profile_manager.carregar_perfil(perfil_path)
    assert recarregado.nome == "Maria Silva Souza"


def test_utilitarios_nome():
    assert profile_manager.nome_curto("Yago Kauã Martins Rocha") == "Yago Rocha"
    assert profile_manager.nome_curto("Ana") == "Ana"
    assert profile_manager.nome_arquivo_seguro("João Álves & Cia") == "Joao_Alves_Cia"
