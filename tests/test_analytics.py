import analytics


def test_metricas_e_rankings():
    vagas = [
        {
            "trilha": "Desenvolvimento",
            "score_aderencia": 90,
            "compativel_horario_local": 1,
            "status": "Entrevista",
            "palavras_chave_ats": "Python | Docker | SQL",
            "pontos_atencao": "AWS | Inglês",
            "red_flags": "",
        },
        {
            "trilha": "Desenvolvimento",
            "score_aderencia": 75,
            "compativel_horario_local": 1,
            "status": "Candidatado",
            "palavras_chave_ats": "Python | React",
            "pontos_atencao": "AWS",
            "red_flags": "Estágio exigindo 2 anos de experiência",
        },
        {
            "trilha": "Suporte e Infra",
            "score_aderencia": 45,
            "compativel_horario_local": 0,
            "status": "Descartada",
            "palavras_chave_ats": "Linux | Redes",
            "pontos_atencao": "Turno noturno",
            "red_flags": "",
        },
    ]

    m = analytics.calcular_metricas_gerais(vagas)
    assert m["total"] == 3
    assert m["score_medio"] == 70.0
    assert m["alta_aderencia"] == 2
    assert m["candidatadas"] == 2
    assert m["entrevistas"] == 1
    assert m["taxa_entrevista"] == 50.0
    assert m["vagas_com_red_flags"] == 1

    trilhas = analytics.resumo_por_trilha(vagas)
    assert trilhas[0]["Trilha"] == "Desenvolvimento"
    assert trilhas[0]["Conversão (%)"] == 50.0

    dist = {d["Faixa"]: d["Quantidade"] for d in analytics.distribuicao_scores(vagas)}
    assert dist["85–100% (Excelente)"] == 1
    assert dist["70–84% (Boa)"] == 1
    assert dist["0–49% (Baixa)"] == 1

    gaps = analytics.ranking_termos(vagas, "pontos_atencao")
    assert gaps[0]["Item"] == "AWS"
    assert gaps[0]["Ocorrências"] == 2

    ats = analytics.ranking_termos(vagas, "palavras_chave_ats")
    assert ats[0]["Item"] == "Python"
    assert ats[0]["Ocorrências"] == 2
