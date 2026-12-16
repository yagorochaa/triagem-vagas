import io
from openpyxl import load_workbook
import excel_exporter


def test_gerar_excel_vagas_formatado(vaga_payload: dict):
    v2 = dict(vaga_payload)
    v2["titulo_vaga"] = "Estágio Suporte"
    v2["trilha"] = "Suporte e Infra"
    v2["score_aderencia"] = 42
    v2["compativel_horario_local"] = False
    v2["red_flags"] = "Turno noturno incompatível | Exige 2 anos de experiência"

    xlsx_bytes = excel_exporter.gerar_excel_vagas_bytes([vaga_payload, v2], nome_candidato="Yago Rocha")
    assert xlsx_bytes[:2] == b"PK"  # assinatura ZIP de arquivo .xlsx válido

    wb = load_workbook(io.BytesIO(xlsx_bytes))
    assert wb.sheetnames == ["Funil de Vagas", "Resumo"]

    ws = wb["Funil de Vagas"]
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:Q3"
    assert ws["A2"].value == 88
    assert ws["A3"].value == 42
    assert ws["N2"].hyperlink is not None
    assert ws["N2"].hyperlink.target == "https://exemplo.com/vagas/1"
    assert "• Turno noturno incompatível" in ws["J3"].value

    ws_res = wb["Resumo"]
    assert "Yago Rocha" in ws_res["A1"].value
    assert ws_res["B3"].value == 2  # Total de Vagas Analisadas
