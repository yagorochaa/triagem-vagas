from __future__ import annotations

import pandas as pd
import streamlit as st

from analytics import (
    calcular_metricas_gerais,
    distribuicao_scores,
    ranking_termos,
    resumo_por_trilha,
)
from engine import analisar_gaps_em_lote
from profile_manager import PerfilCandidato


def render_aba_analytics(vagas: list, perfil: PerfilCandidato) -> None:
    st.subheader("📈 Analytics do Funil & Análise de Gaps")
    st.caption(
        "Descubra quais trilhas convertem melhor, quais requisitos mais faltam no seu perfil "
        "e onde focar seus estudos nos próximos 30 dias."
    )

    if not vagas:
        st.info("Analise algumas vagas primeiro para liberar os gráficos e o diagnóstico de gaps.")
        return

    lista_vagas = [dict(v) for v in vagas]
    m = calcular_metricas_gerais(lista_vagas)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Analisadas", m["total"])
    k2.metric("Score Médio", f"{m['score_medio']}%")
    k3.metric("Conversão p/ Entrevista", f"{m['taxa_entrevista']}%")
    k4.metric("Vagas com Red Flags", m["vagas_com_red_flags"])

    st.divider()

    g1, g2 = st.columns(2)
    with g1:
        st.markdown("#### 🎯 Distribuição de Scores")
        df_scores = pd.DataFrame(distribuicao_scores(lista_vagas)).set_index("Faixa")
        st.bar_chart(df_scores)

    with g2:
        st.markdown("#### 🧭 Desempenho por Trilha")
        df_trilhas = pd.DataFrame(resumo_por_trilha(lista_vagas))
        st.dataframe(df_trilhas, use_container_width=True, hide_index=True)

    st.divider()

    r1, r2 = st.columns(2)
    with r1:
        st.markdown("#### ⚠️ Top Pontos de Atenção (Gaps Recorrentes)")
        gaps = ranking_termos(lista_vagas, "pontos_atencao", top_n=10)
        if gaps:
            st.dataframe(pd.DataFrame(gaps), use_container_width=True, hide_index=True)
        else:
            st.caption("Nenhum ponto de atenção registrado ainda.")

    with r2:
        st.markdown("#### 🔑 Palavras-chave ATS Mais Pedidas")
        ats = ranking_termos(lista_vagas, "palavras_chave_ats", top_n=10)
        if ats:
            st.dataframe(pd.DataFrame(ats), use_container_width=True, hide_index=True)
        else:
            st.caption("Nenhuma palavra-chave registrada ainda.")

    red_flags = ranking_termos(lista_vagas, "red_flags", top_n=8)
    if red_flags:
        st.markdown("#### 🚩 Red Flags Detectados nas Vagas")
        st.dataframe(pd.DataFrame(red_flags), use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("#### 🤖 Diagnóstico Consolidado com IA — O que está faltando no meu perfil?")
    if st.button("✨ Gerar Análise de Gaps + Plano de 30 dias", type="primary"):
        with st.spinner("Cruzando todas as suas vagas com o perfil atual..."):
            try:
                diagnostico = analisar_gaps_em_lote(lista_vagas, perfil=perfil)
                st.session_state["analytics_diagnostico_ia"] = diagnostico
            except Exception as err:
                st.error(f"Erro ao gerar diagnóstico: {err}")

    if "analytics_diagnostico_ia" in st.session_state:
        st.markdown(st.session_state["analytics_diagnostico_ia"])
