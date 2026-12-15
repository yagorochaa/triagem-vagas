from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from pydantic import BaseModel, Field

PERFIL_PATH = Path("perfil.json")
CURRICULO_TXT_PATH = Path("curriculo.txt")


class Experiencia(BaseModel):
    empresa: str = ""
    local: str = ""
    cargo: str = ""
    periodo: str = ""
    atividades: list[str] = Field(default_factory=list)


class Formacao(BaseModel):
    instituicao: str = ""
    local: str = ""
    curso: str = ""
    detalhes: str = ""


class Projeto(BaseModel):
    id: str = ""
    titulo: str = ""
    stack: str = ""
    descricao: str = ""


class Competencias(BaseModel):
    linguagens_frameworks: str = ""
    bancos_cloud_infra: str = ""
    seguranca: str = ""
    cursos: str = ""
    idiomas: str = ""
    adicionais: str = ""


class RegrasTriagem(BaseModel):
    cidade_uf: str = "Belém/PA"
    aceita_remoto: bool = True
    turnos_disponiveis: str = "manhã e tarde"
    restricao_turno: str = "Estuda à noite (não disponível para estágio noturno)"
    trilhas_alvo: list[str] = Field(
        default_factory=lambda: [
            "Desenvolvimento",
            "Suporte e Infra",
            "Cibersegurança",
            "TI Geral",
        ]
    )


class PerfilCandidato(BaseModel):
    nome: str = "Seu Nome Completo"
    cidade_uf: str = "Cidade, UF"
    telefone: str = "(00) 00000-0000"
    email: str = "seu.email@exemplo.com"
    github: str = "github.com/seu-usuario"
    linkedin: str = "linkedin.com/in/seu-usuario"
    objetivo_padrao: str = "Estágio em Tecnologia da Informação"
    resumo_padrao: str = ""
    regras_triagem: RegrasTriagem = Field(default_factory=RegrasTriagem)
    experiencias: list[Experiencia] = Field(default_factory=list)
    formacoes: list[Formacao] = Field(default_factory=list)
    projetos: list[Projeto] = Field(default_factory=list)
    competencias: Competencias = Field(default_factory=Competencias)


def perfil_padrao_exemplo() -> PerfilCandidato:
    return PerfilCandidato(
        nome="Seu Nome Completo",
        cidade_uf="São Paulo, SP",
        telefone="(11) 99999-0000",
        email="seu.email@exemplo.com",
        github="github.com/seu-usuario",
        linkedin="linkedin.com/in/seu-usuario",
        objetivo_padrao="Estágio em Tecnologia da Informação",
        resumo_padrao=(
            "Estudante de Tecnologia da Informação com experiência em projetos web, "
            "APIs REST e bancos de dados relacionais."
        ),
        regras_triagem=RegrasTriagem(
            cidade_uf="São Paulo/SP",
            aceita_remoto=True,
            turnos_disponiveis="manhã e tarde",
            restricao_turno="Aulas no turno noturno",
        ),
        experiencias=[
            Experiencia(
                empresa="Empresa Exemplo Ltda",
                local="São Paulo, SP",
                cargo="Estagiário de TI",
                periodo="Jan/2026 - Atual",
                atividades=[
                    "Suporte técnico aos usuários e manutenção de estações de trabalho.",
                    "Apoio no desenvolvimento e automação de rotinas internas com Python.",
                ],
            )
        ],
        formacoes=[
            Formacao(
                instituicao="Universidade Exemplo",
                local="São Paulo, SP",
                curso="Bacharelado em Ciência da Computação",
                detalhes="Ingresso: 2024 | Conclusão prevista: 2028 (Turno Noturno)",
            )
        ],
        projetos=[
            Projeto(
                id="ProjetoExemplo",
                titulo="ProjetoExemplo — Sistema Web de Gestão",
                stack="Python, FastAPI, PostgreSQL, Docker",
                descricao="Aplicação web com autenticação JWT, API REST e deploy containerizado.",
            )
        ],
        competencias=Competencias(
            linguagens_frameworks="Python, JavaScript, TypeScript, SQL, React, FastAPI",
            bancos_cloud_infra="PostgreSQL, SQLite, Docker, Git/GitHub, Linux, Windows",
            seguranca="Fundamentos de segurança da informação e autenticação JWT",
            cursos="Git/GitHub (20h), Python Completo (60h)",
            idiomas="Português nativo | Inglês intermediário",
            adicionais="Disponibilidade nos turnos manhã e tarde.",
        ),
    )


def carregar_perfil(path: Path | None = None) -> PerfilCandidato:
    alvo = path or PERFIL_PATH
    if not alvo.exists():
        exemplo = Path("perfil.example.json")
        if exemplo.exists() and alvo == PERFIL_PATH:
            dados = json.loads(exemplo.read_text(encoding="utf-8"))
            perfil = PerfilCandidato.model_validate(dados)
        else:
            perfil = perfil_padrao_exemplo()
        salvar_perfil(perfil, path=alvo, sincronizar_txt=False)
        return perfil

    dados = json.loads(alvo.read_text(encoding="utf-8"))
    return PerfilCandidato.model_validate(dados)


def salvar_perfil(
    perfil: PerfilCandidato,
    path: Path | None = None,
    sincronizar_txt: bool = True,
) -> None:
    alvo = path or PERFIL_PATH
    alvo.write_text(
        json.dumps(perfil.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if sincronizar_txt and alvo == PERFIL_PATH:
        CURRICULO_TXT_PATH.write_text(perfil_para_texto(perfil), encoding="utf-8")


def nome_arquivo_seguro(texto: str, fallback: str = "Candidato") -> str:
    nfkd = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    limpo = re.sub(r"[^a-zA-Z0-9_-]+", "_", sem_acento).strip("_")
    return limpo or fallback


def nome_curto(nome: str) -> str:
    partes = [p for p in (nome or "").strip().split() if p]
    if len(partes) >= 2:
        return f"{partes[0]} {partes[-1]}"
    return partes[0] if partes else "Candidato"


def perfil_para_texto(perfil: PerfilCandidato) -> str:
    linhas: list[str] = [
        perfil.nome.upper(),
        f"{perfil.cidade_uf} | {perfil.telefone} | {perfil.email}",
        f"GitHub: {perfil.github} | LinkedIn: {perfil.linkedin}",
        "",
        "OBJETIVO",
        perfil.objetivo_padrao,
    ]

    if perfil.resumo_padrao.strip():
        linhas.extend(["", "RESUMO PROFISSIONAL", perfil.resumo_padrao.strip()])

    if perfil.formacoes:
        linhas.extend(["", "FORMAÇÃO ACADÊMICA"])
        for form in perfil.formacoes:
            local = f" | {form.local}" if form.local else ""
            linhas.append(f"{form.curso} — {form.instituicao}{local}")
            if form.detalhes:
                linhas.append(form.detalhes)

    if perfil.experiencias:
        linhas.extend(["", "EXPERIÊNCIA PROFISSIONAL"])
        for exp in perfil.experiencias:
            local = f" — {exp.local}" if exp.local else ""
            linhas.append(f"{exp.empresa}{local}")
            linhas.append(f"{exp.cargo} | {exp.periodo}")
            for at in exp.atividades:
                if at.strip():
                    linhas.append(f"- {at.strip().lstrip('- ')}")
            linhas.append("")

    if perfil.projetos:
        linhas.append("PROJETOS")
        for proj in perfil.projetos:
            linhas.append(f"- {proj.id} ({proj.stack}): {proj.descricao}")

    comp = perfil.competencias
    linhas.extend(["", "HABILIDADES TÉCNICAS"])
    if comp.linguagens_frameworks:
        linhas.append(f"- Linguagens e Frameworks: {comp.linguagens_frameworks}")
    if comp.bancos_cloud_infra:
        linhas.append(f"- Bancos, Cloud e Infraestrutura: {comp.bancos_cloud_infra}")
    if comp.seguranca:
        linhas.append(f"- Segurança: {comp.seguranca}")

    if comp.cursos:
        linhas.extend(["", "CURSOS", f"- {comp.cursos}"])

    linhas.extend(["", "DISPONIBILIDADE E ADICIONAIS"])
    if comp.idiomas:
        linhas.append(f"- {comp.idiomas}")
    if comp.adicionais:
        linhas.append(f"- {comp.adicionais}")

    reg = perfil.regras_triagem
    remoto_txt = "Sim" if reg.aceita_remoto else "Não"
    linhas.append(
        f"- Localidade base: {reg.cidade_uf} | Aceita remoto: {remoto_txt} | "
        f"Turnos disponíveis: {reg.turnos_disponiveis} | Restrições: {reg.restricao_turno}"
    )

    return "\n".join(linhas).strip() + "\n"
