from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import (
    atualizar_status,
    buscar_por_hash,
    buscar_por_id,
    gerar_hash,
    init_db,
    listar_vagas,
    salvar_vaga,
)
from engine import analisar_com_ia, extrair_link
from profile_manager import carregar_perfil
from scraper import extrair_vaga_por_url


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Copiloto de Vagas TI — API",
    version="2.0.0",
    description="API local para integração da extensão de navegador e automações com o Copiloto de Vagas.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?|(chrome|moz|edge)-extension://.*)$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)


class NovaVagaTextoRequest(BaseModel):
    texto: str = Field(min_length=20, description="Texto completo da vaga capturado da página.")
    link: str = Field(default="", description="URL da vaga.")


class NovaVagaUrlRequest(BaseModel):
    url: str = Field(min_length=8, description="URL pública da vaga para scraping.")


class AtualizarStatusRequest(BaseModel):
    status: str = Field(pattern="^(Nova|Candidatado|Entrevista|Descartada)$")


def _ingerir_texto(texto: str, link: str = "") -> dict:
    init_db()
    texto_limpo = texto.strip()
    h = gerar_hash(texto_limpo)
    existente = buscar_por_hash(h)
    if existente:
        item = dict(existente)
        return {
            "status": "duplicate",
            "id": item["id"],
            "titulo_vaga": item["titulo_vaga"],
            "empresa": item["empresa"],
            "trilha": item["trilha"],
            "score_aderencia": item["score_aderencia"],
            "compativel_horario_local": bool(item["compativel_horario_local"]),
            "bolsa_ou_salario": item.get("bolsa_ou_salario", "Nao informado"),
            "red_flags": [rf for rf in (item.get("red_flags") or "").split(" | ") if rf],
        }

    perfil = carregar_perfil()
    try:
        analise = analisar_com_ia(texto_limpo, perfil=perfil)
    except Exception as err:
        raise HTTPException(status_code=502, detail=f"Erro ao analisar vaga com IA: {err}") from err

    link_final = extrair_link(texto_limpo, link)
    vaga_id = salvar_vaga(
        {
            "hash_conteudo": h,
            "titulo_vaga": analise.titulo_vaga,
            "empresa": analise.empresa,
            "trilha": analise.trilha,
            "local_e_modelo": analise.local_e_modelo,
            "compativel_horario_local": analise.compativel_horario_local,
            "score_aderencia": analise.score_aderencia,
            "link": link_final,
            "resumo_adaptado": analise.resumo_adaptado,
            "palavras_chave_ats": " | ".join(analise.palavras_chave_ats),
            "projetos_prioritarios": " | ".join(analise.projetos_prioritarios),
            "pontos_fortes": " | ".join(analise.pontos_fortes),
            "pontos_atencao": " | ".join(analise.pontos_atencao),
            "mensagem_candidatura": analise.mensagem_candidatura,
            "texto_original": texto_limpo,
            "bolsa_ou_salario": analise.bolsa_ou_salario,
            "beneficios": " | ".join(analise.beneficios),
            "carga_horaria": analise.carga_horaria,
            "red_flags": " | ".join(analise.red_flags),
        }
    )

    return {
        "status": "created",
        "id": vaga_id,
        "titulo_vaga": analise.titulo_vaga,
        "empresa": analise.empresa,
        "trilha": analise.trilha,
        "score_aderencia": analise.score_aderencia,
        "compativel_horario_local": analise.compativel_horario_local,
        "bolsa_ou_salario": analise.bolsa_ou_salario,
        "red_flags": analise.red_flags,
    }


@app.get("/health")
def health() -> dict:
    init_db()
    perfil = carregar_perfil()
    return {
        "status": "ok",
        "perfil": perfil.nome,
        "total_vagas": len(listar_vagas()),
    }


@app.get("/vagas")
def get_vagas() -> list[dict]:
    init_db()
    saida = []
    for row in listar_vagas():
        item = dict(row)
        item.pop("texto_original", None)
        item["compativel_horario_local"] = bool(item["compativel_horario_local"])
        saida.append(item)
    return saida


@app.post("/vagas", status_code=201)
def criar_vaga_texto(payload: NovaVagaTextoRequest) -> dict:
    return _ingerir_texto(payload.texto, payload.link)


@app.post("/vagas/url", status_code=201)
def criar_vaga_url(payload: NovaVagaUrlRequest) -> dict:
    try:
        resultado = extrair_vaga_por_url(payload.url)
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err)) from err
    return _ingerir_texto(resultado.texto, resultado.url)


@app.patch("/vagas/{vaga_id}/status")
def patch_status(vaga_id: int, payload: AtualizarStatusRequest) -> dict:
    init_db()
    if buscar_por_id(vaga_id) is None:
        raise HTTPException(status_code=404, detail="Vaga não encontrada.")
    atualizar_status(vaga_id, payload.status)
    return {"id": vaga_id, "status": payload.status}
