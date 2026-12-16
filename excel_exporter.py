from __future__ import annotations

import io
import math
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from analytics import calcular_metricas_gerais, resumo_por_trilha

COR_HEADER = "16325C"
COR_SUBHEADER = "1E3A5F"
COR_ZEBRA = "F8FAFC"
COR_BORDA = "DCE3EE"

BORDA_FINA = Border(
    left=Side(style="thin", color=COR_BORDA),
    right=Side(style="thin", color=COR_BORDA),
    top=Side(style="thin", color=COR_BORDA),
    bottom=Side(style="thin", color=COR_BORDA),
)

FILL_HEADER = PatternFill("solid", fgColor=COR_HEADER)
FILL_ZEBRA = PatternFill("solid", fgColor=COR_ZEBRA)
FILL_VERDE = PatternFill("solid", fgColor="DCFCE7")
FILL_AMARELO = PatternFill("solid", fgColor="FEF3C7")
FILL_VERMELHO = PatternFill("solid", fgColor="FEE2E2")
FILL_RED_FLAG = PatternFill("solid", fgColor="FEF2F2")
FILL_KPI_LABEL = PatternFill("solid", fgColor="EFF4FB")

FONT_HEADER = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
FONT_PADRAO = Font(name="Calibri", size=10, color="1F2937")
FONT_NEGRITO = Font(name="Calibri", size=10, bold=True, color="1F2937")
FONT_VERDE = Font(name="Calibri", size=10, bold=True, color="166534")
FONT_AMARELO = Font(name="Calibri", size=10, bold=True, color="92400E")
FONT_VERMELHO = Font(name="Calibri", size=10, bold=True, color="991B1B")
FONT_LINK = Font(name="Calibri", size=10, color="1D4ED8", underline="single")
FONT_TITULO_RESUMO = Font(name="Calibri", size=13, bold=True, color=COR_HEADER)

COLUNAS_FUNIL: list[tuple[str, float]] = [
    ("Score (%)", 11),
    ("Status", 14),
    ("Trilha", 18),
    ("Título da Vaga", 34),
    ("Empresa", 22),
    ("Local / Modelo", 24),
    ("Compatível", 13),
    ("Bolsa / Salário", 18),
    ("Carga Horária", 18),
    ("Red Flags", 32),
    ("Data Candidatura", 16),
    ("Data Entrevista", 18),
    ("Contato Recrutador", 22),
    ("Link", 16),
    ("Palavras-chave ATS", 30),
    ("Projetos Prioritários", 24),
    ("Mensagem Pronta", 52),
]


def _estimar_altura_linha(valores: list, larguras: list[float]) -> float:
    max_linhas = 1
    for val, larg in zip(valores, larguras):
        texto = str(val or "")
        if not texto:
            continue
        larg_util = max(8, int(larg * 0.92))
        linhas_par = sum(max(1, math.ceil(len(parte) / larg_util)) for parte in texto.splitlines())
        if linhas_par > max_linhas:
            max_linhas = linhas_par
    # Limita altura máxima para não ficar exagerado em mensagens muito longas
    return min(max(22.0, max_linhas * 15.0 + 6.0), 110.0)


def gerar_excel_vagas_bytes(vagas: Iterable[dict], nome_candidato: str = "") -> bytes:
    lista = [dict(v) for v in vagas]
    wb = Workbook()

    # ==========================================================
    # ABA 1: FUNIL DE VAGAS
    # ==========================================================
    ws = wb.active
    ws.title = "Funil de Vagas"
    ws.views.sheetView[0].showGridLines = True

    larguras = [larg for _, larg in COLUNAS_FUNIL]
    ws.row_dimensions[1].height = 28

    for col_idx, (titulo, larg) in enumerate(COLUNAS_FUNIL, start=1):
        cell = ws.cell(row=1, column=col_idx, value=titulo)
        cell.font = FONT_HEADER
        cell.fill = FILL_HEADER
        cell.border = BORDA_FINA
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(col_idx)].width = larg

    for row_idx, v in enumerate(lista, start=2):
        score = int(v.get("score_aderencia") or 0)
        compativel = bool(v.get("compativel_horario_local"))
        link_val = (v.get("link") or "").strip()
        link_valido = link_val.startswith(("http://", "https://"))
        red_flags = (v.get("red_flags") or "").replace(" | ", "\n• ")
        if red_flags:
            red_flags = "• " + red_flags

        valores = [
            score,
            v.get("status", "Nova"),
            v.get("trilha", ""),
            v.get("titulo_vaga", ""),
            v.get("empresa", ""),
            v.get("local_e_modelo", ""),
            "Sim" if compativel else "Não",
            v.get("bolsa_ou_salario") or "Não informado",
            v.get("carga_horaria") or "Não informado",
            red_flags,
            v.get("data_candidatura") or "",
            v.get("data_entrevista") or "",
            v.get("contato_recrutador") or "",
            "Abrir vaga" if link_valido else (link_val or "Não informado"),
            (v.get("palavras_chave_ats") or "").replace(" | ", ", "),
            (v.get("projetos_prioritarios") or "").replace(" | ", ", "),
            v.get("mensagem_candidatura") or "",
        ]

        eh_par = row_idx % 2 == 0
        for col_idx, val in enumerate(valores, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = FONT_PADRAO
            cell.border = BORDA_FINA
            if eh_par:
                cell.fill = FILL_ZEBRA

            if col_idx in (1, 2, 7, 11, 12, 14):
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

            # Formatação condicional de Score (%)
            if col_idx == 1:
                cell.number_format = '0"%"'
                if score >= 75:
                    cell.fill = FILL_VERDE
                    cell.font = FONT_VERDE
                elif score >= 50:
                    cell.fill = FILL_AMARELO
                    cell.font = FONT_AMARELO
                else:
                    cell.fill = FILL_VERMELHO
                    cell.font = FONT_VERMELHO
            elif col_idx == 4:
                cell.font = FONT_NEGRITO
            elif col_idx == 7:
                cell.font = FONT_VERDE if compativel else FONT_VERMELHO
            elif col_idx == 10 and red_flags:
                cell.fill = FILL_RED_FLAG
                cell.font = FONT_VERMELHO
            elif col_idx == 14 and link_valido:
                cell.hyperlink = link_val
                cell.font = FONT_LINK

        ws.row_dimensions[row_idx].height = _estimar_altura_linha(valores, larguras)

    ws.freeze_panes = "A2"
    ultima_linha = max(1, len(lista) + 1)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUNAS_FUNIL))}{ultima_linha}"

    # ==========================================================
    # ABA 2: RESUMO & MÉTRICAS POR TRILHA
    # ==========================================================
    ws_res = wb.create_sheet(title="Resumo")
    ws_res.views.sheetView[0].showGridLines = True

    titulo_resumo = f"Resumo do Funil de Vagas — {nome_candidato}" if nome_candidato else "Resumo do Funil de Vagas"
    ws_res["A1"] = titulo_resumo
    ws_res["A1"].font = FONT_TITULO_RESUMO
    ws_res.row_dimensions[1].height = 26

    m = calcular_metricas_gerais(lista)
    kpis = [
        ("Total de Vagas Analisadas", m["total"]),
        ("Score Médio (%)", f"{m['score_medio']}%"),
        ("Alta Aderência (≥ 75% e Compatível)", m["alta_aderencia"]),
        ("Candidaturas Enviadas", m["candidatadas"]),
        ("Em Entrevista", m["entrevistas"]),
        ("Taxa de Conversão p/ Entrevista", f"{m['taxa_entrevista']}%"),
        ("Vagas com Red Flags", m["vagas_com_red_flags"]),
    ]

    for idx, (lbl, val) in enumerate(kpis, start=3):
        c_lbl = ws_res.cell(row=idx, column=1, value=lbl)
        c_val = ws_res.cell(row=idx, column=2, value=val)
        c_lbl.font = FONT_NEGRITO
        c_lbl.fill = FILL_KPI_LABEL
        c_lbl.border = BORDA_FINA
        c_lbl.alignment = Alignment(horizontal="left", vertical="center")
        c_val.font = FONT_NEGRITO
        c_val.border = BORDA_FINA
        c_val.alignment = Alignment(horizontal="center", vertical="center")
        ws_res.row_dimensions[idx].height = 21

    linha_tbl = len(kpis) + 5
    ws_res.cell(row=linha_tbl - 1, column=1, value="Desempenho por Trilha").font = FONT_TITULO_RESUMO

    cols_trilha = ["Trilha", "Vagas", "Score Médio (%)", "Candidatadas", "Entrevistas", "Conversão (%)"]
    ws_res.row_dimensions[linha_tbl].height = 24
    for col_idx, titulo in enumerate(cols_trilha, start=1):
        c = ws_res.cell(row=linha_tbl, column=col_idx, value=titulo)
        c.font = FONT_HEADER
        c.fill = FILL_HEADER
        c.border = BORDA_FINA
        c.alignment = Alignment(horizontal="center", vertical="center")

    for offset, row_data in enumerate(resumo_por_trilha(lista), start=1):
        r_num = linha_tbl + offset
        ws_res.row_dimensions[r_num].height = 20
        for col_idx, chave in enumerate(cols_trilha, start=1):
            c = ws_res.cell(row=r_num, column=col_idx, value=row_data[chave])
            c.font = FONT_NEGRITO if col_idx == 1 else FONT_PADRAO
            c.border = BORDA_FINA
            if offset % 2 == 0:
                c.fill = FILL_ZEBRA
            c.alignment = Alignment(
                horizontal="left" if col_idx == 1 else "center",
                vertical="center",
            )

    larguras_res = [36, 16, 18, 16, 14, 16]
    for idx, larg in enumerate(larguras_res, start=1):
        ws_res.column_dimensions[get_column_letter(idx)].width = larg

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
