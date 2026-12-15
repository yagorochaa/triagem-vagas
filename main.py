import csv
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from profile_manager import PerfilCandidato, carregar_perfil, perfil_para_texto

load_dotenv()

PASTA_VAGAS = Path("vagas")
PASTA_SAIDA = Path("saida")
ARQUIVO_CSV = PASTA_SAIDA / "ranking_vagas.csv"


class AnaliseVaga(BaseModel):
    titulo_vaga: str = Field(description="Titulo do cargo anunciado.")
    empresa: str = Field(description="Nome da empresa ou 'Nao informado'.")
    local_e_modelo: str = Field(description="Cidade/UF e modelo.")
    compativel_horario_local: bool = Field(
        description="True se horario e localidade/modalidade sao compativeis com a disponibilidade do candidato."
    )
    score_aderencia: int = Field(ge=0, le=100, description="Nota de 0 a 100.")
    pontos_fortes: list[str] = Field(description="Requisitos atendidos.")
    pontos_atencao: list[str] = Field(description="Gaps ou pontos de atencao.")
    mensagem_candidatura: str = Field(description="Mensagem curta para recrutador.")


def extrair_link(texto_vaga: str) -> str:
    for linha in texto_vaga.splitlines():
        if linha.lower().startswith("link:"):
            return linha.split(":", 1)[1].strip()
    return "Nao informado"


def analisar_vaga(
    client: genai.Client,
    modelo: str,
    perfil: PerfilCandidato,
    texto_vaga: str,
) -> AnaliseVaga:
    curriculo = perfil_para_texto(perfil)
    regras = perfil.regras_triagem
    remoto_txt = "ou Remoto" if regras.aceita_remoto else "(sem remoto)"
    prompt = f"""
Analise a compatibilidade entre o CURRICULO e a VAGA.
Candidato: {perfil.nome} | Localidade base: {regras.cidade_uf} {remoto_txt} | Turnos disponiveis: {regras.turnos_disponiveis} | Restricao: {regras.restricao_turno}.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}
"""
    resposta = client.models.generate_content(
        model=modelo,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=AnaliseVaga,
            temperature=0.2,
        ),
    )
    return AnaliseVaga.model_validate_json(resposta.text)


def main() -> None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "cole_sua_chave_aqui":
        raise RuntimeError("Defina sua GEMINI_API_KEY real no arquivo .env.")

    modelo = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    PASTA_VAGAS.mkdir(parents=True, exist_ok=True)
    PASTA_SAIDA.mkdir(parents=True, exist_ok=True)

    perfil = carregar_perfil()
    arquivos_vagas = sorted(PASTA_VAGAS.glob("*.txt"))
    if not arquivos_vagas:
        print(f"Nenhum arquivo .txt encontrado em '{PASTA_VAGAS.resolve()}'. Adicione vagas .txt e rode novamente.")
        return

    client = genai.Client(api_key=api_key)
    resultados = []

    for arquivo in arquivos_vagas:
        texto_vaga = arquivo.read_text(encoding="utf-8").strip()
        if not texto_vaga:
            continue
        link = extrair_link(texto_vaga)
        analise = analisar_vaga(client, modelo, perfil, texto_vaga)
        resultados.append((arquivo.name, link, analise))
        print(f"[{analise.score_aderencia:3d}%] {analise.titulo_vaga} - {analise.empresa}")

    resultados.sort(key=lambda item: item[2].score_aderencia, reverse=True)
    with ARQUIVO_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([
            "Score (%)", "Compativel", "Titulo", "Empresa", "Local/Modelo",
            "Link", "Pontos Fortes", "Pontos de Atencao", "Mensagem Pronta", "Arquivo"
        ])
        for nome_arquivo, link, analise in resultados:
            writer.writerow([
                analise.score_aderencia,
                "Sim" if analise.compativel_horario_local else "Nao",
                analise.titulo_vaga,
                analise.empresa,
                analise.local_e_modelo,
                link,
                " | ".join(analise.pontos_fortes),
                " | ".join(analise.pontos_atencao),
                analise.mensagem_candidatura,
                nome_arquivo,
            ])
    print(f"CSV salvo em: {ARQUIVO_CSV.resolve()}")


if __name__ == "__main__":
    main()
