from __future__ import annotations

from collections import Counter, defaultdict
import re
from typing import Iterable


def _dividir_itens(valor: str | None) -> list[str]:
    if not valor:
        return []
    partes = re.split(r"\s*\|\s*|\s*;\s*|\n+", str(valor))
    return [p.strip() for p in partes if p and p.strip()]


def calcular_metricas_gerais(vagas: Iterable[dict]) -> dict:
    lista = [dict(v) for v in vagas]
    total = len(lista)
    if total == 0:
        return {
            "total": 0,
            "score_medio": 0.0,
            "alta_aderencia": 0,
            "candidatadas": 0,
            "entrevistas": 0,
            "descartadas": 0,
            "taxa_entrevista": 0.0,
            "vagas_com_red_flags": 0,
        }

    score_medio = round(sum(int(v.get("score_aderencia") or 0) for v in lista) / total, 1)
    alta_aderencia = sum(
        1
        for v in lista
        if int(v.get("score_aderencia") or 0) >= 75 and int(v.get("compativel_horario_local") or 0) == 1
    )
    candidatadas = sum(1 for v in lista if v.get("status") in ("Candidatado", "Entrevista"))
    entrevistas = sum(1 for v in lista if v.get("status") == "Entrevista")
    descartadas = sum(1 for v in lista if v.get("status") == "Descartada")
    taxa_entrevista = round((entrevistas / candidatadas) * 100, 1) if candidatadas > 0 else 0.0
    vagas_com_red_flags = sum(1 for v in lista if _dividir_itens(v.get("red_flags")))

    return {
        "total": total,
        "score_medio": score_medio,
        "alta_aderencia": alta_aderencia,
        "candidatadas": candidatadas,
        "entrevistas": entrevistas,
        "descartadas": descartadas,
        "taxa_entrevista": taxa_entrevista,
        "vagas_com_red_flags": vagas_com_red_flags,
    }


def resumo_por_trilha(vagas: Iterable[dict]) -> list[dict]:
    grupos: dict[str, list[dict]] = defaultdict(list)
    for v in vagas:
        item = dict(v)
        trilha = (item.get("trilha") or "TI Geral").strip()
        grupos[trilha].append(item)

    linhas = []
    for trilha, itens in grupos.items():
        qtd = len(itens)
        media = round(sum(int(i.get("score_aderencia") or 0) for i in itens) / qtd, 1)
        cand = sum(1 for i in itens if i.get("status") in ("Candidatado", "Entrevista"))
        ent = sum(1 for i in itens if i.get("status") == "Entrevista")
        conv = round((ent / cand) * 100, 1) if cand > 0 else 0.0
        linhas.append(
            {
                "Trilha": trilha,
                "Vagas": qtd,
                "Score Médio (%)": media,
                "Candidatadas": cand,
                "Entrevistas": ent,
                "Conversão (%)": conv,
            }
        )
    linhas.sort(key=lambda r: (r["Vagas"], r["Score Médio (%)"]), reverse=True)
    return linhas


def distribuicao_scores(vagas: Iterable[dict]) -> list[dict]:
    faixas = {
        "0–49% (Baixa)": 0,
        "50–69% (Média)": 0,
        "70–84% (Boa)": 0,
        "85–100% (Excelente)": 0,
    }
    for v in vagas:
        s = int(dict(v).get("score_aderencia") or 0)
        if s < 50:
            faixas["0–49% (Baixa)"] += 1
        elif s < 70:
            faixas["50–69% (Média)"] += 1
        elif s < 85:
            faixas["70–84% (Boa)"] += 1
        else:
            faixas["85–100% (Excelente)"] += 1
    return [{"Faixa": k, "Quantidade": v} for k, v in faixas.items()]


def ranking_termos(
    vagas: Iterable[dict],
    campo: str,
    top_n: int = 12,
    score_minimo: int = 0,
) -> list[dict]:
    contagem: Counter[str] = Counter()
    display_map: dict[str, str] = {}

    for v in vagas:
        item = dict(v)
        if int(item.get("score_aderencia") or 0) < score_minimo:
            continue
        for termo in _dividir_itens(item.get(campo)):
            chave = termo.lower()
            contagem[chave] += 1
            if chave not in display_map:
                display_map[chave] = termo

    return [
        {"Item": display_map[chave], "Ocorrências": qtd}
        for chave, qtd in contagem.most_common(top_n)
    ]
