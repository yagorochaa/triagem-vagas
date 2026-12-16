from __future__ import annotations

from datetime import date
import json
import re
import streamlit as st
import streamlit.components.v1 as components

from database import (
    atualizar_acompanhamento,
    atualizar_edicao_pdf,
    atualizar_status,
    excluir_vaga,
    registrar_followup,
    salvar_carta_ou_email,
    salvar_chat_entrevista,
    salvar_roteiro_entrevista,
)
from engine import (
    avaliar_resposta_entrevista,
    gerar_carta_apresentacao,
    gerar_email_candidatura,
    gerar_mensagem_followup,
    gerar_roteiro_entrevista,
    iniciar_entrevista_interativa,
    responder_pergunta_formulario,
    traduzir_curriculo_para_en,
)
from pdf_builder import (
    aplicar_traducao_en,
    gerar_curriculo_pdf_bytes,
    gerar_preview_html_curriculo,
)
from profile_manager import PerfilCandidato


@st.cache_data(show_spinner=False)
def gerar_pdf_cacheado(
    perfil_json: str,
    titulo_vaga: str,
    resumo_adaptado: str,
    palavras_chave_ats: str,
    projetos_prioritarios: str,
    idioma: str = "PT",
) -> bytes:
    perfil_obj = PerfilCandidato.model_validate_json(perfil_json)
    return gerar_curriculo_pdf_bytes(
        {
            "titulo_vaga": titulo_vaga,
            "resumo_adaptado": resumo_adaptado,
            "palavras_chave_ats": palavras_chave_ats,
            "projetos_prioritarios": projetos_prioritarios,
        },
        perfil=perfil_obj,
        idioma=idioma,
    )


def _dividir_pipe(valor: str | None) -> list[str]:
    return [item.strip() for item in (valor or "").split(" | ") if item.strip()]


def _carregar_chat(raw_json: str | None) -> list[dict]:
    try:
        data = json.loads(raw_json or "[]")
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def render_card_vaga(
    vaga_row,
    perfil: PerfilCandidato,
    perfil_json_atual: str,
    slug_candidato: str,
) -> None:
    v = dict(vaga_row)
    vid = v["id"]
    red_flags = _dividir_pipe(v.get("red_flags"))
    badge_compat = "✅ Compatível" if v["compativel_horario_local"] else "⚠️ Conferir Local/Turno"
    badge_rf = f" | 🚩 {len(red_flags)} Red Flag(s)" if red_flags else ""
    header = (
        f"[{v['score_aderencia']}%] {v['titulo_vaga']} — {v['empresa']} | "
        f"{v['trilha']} | {badge_compat}{badge_rf} ({v['status']})"
    )

    with st.expander(header, expanded=(v["status"] == "Nova" and v["score_aderencia"] >= 75)):
        tab_geral, tab_pdf, tab_textos, tab_agenda, tab_entrevista = st.tabs(
            [
                "📊 Diagnóstico",
                "📄 Editor & Prévia PDF",
                "✉️ Formulário, Carta & E-mail",
                "📅 Agenda & Follow-up",
                "🎤 Simulador de Entrevista",
            ]
        )

        nome_empresa_limpo = re.sub(r"[^a-zA-Z0-9_-]+", "_", v["empresa"]).strip("_") or "Vaga"

        # ==========================================================
        # ABA 1: DIAGNÓSTICO + RED FLAGS + COMPENSAÇÃO
        # ==========================================================
        with tab_geral:
            if red_flags:
                st.error(
                    "**🚩 Red Flags detectados nesta vaga:**\n"
                    + "\n".join(f"- {rf}" for rf in red_flags)
                )

            c_info, c_acao = st.columns([3, 1])
            with c_info:
                st.markdown(
                    f"**Local/Modelo:** {v['local_e_modelo']}  |  **Registrada em:** {v['criado_em']}"
                )
                bolsa = v.get("bolsa_ou_salario") or "Nao informado"
                carga = v.get("carga_horaria") or "Nao informado"
                beneficios = v.get("beneficios") or ""
                st.markdown(f"**💰 Bolsa/Salário:** {bolsa}  |  **🕒 Carga Horária:** {carga}")
                if beneficios:
                    st.markdown(f"**🎁 Benefícios:** {beneficios.replace(' | ', ', ')}")

                if v["link"] and v["link"] != "Nao informado":
                    st.markdown(f"🔗 **Link da vaga:** [{v['link']}]({v['link']})")

                if v["projetos_prioritarios"]:
                    st.markdown(f"🏆 **Projetos priorizados no PDF:** `{v['projetos_prioritarios']}`")

                st.markdown("**🔑 Palavras-chave ATS:**")
                st.code(v["palavras_chave_ats"], language=None)

                st.markdown("**📝 Resumo Adaptado:**")
                st.code(v["resumo_adaptado"], language=None)

                st.markdown("**💬 Mensagem Pronta para Recrutador:**")
                st.code(v["mensagem_candidatura"], language=None)

                col_pf, col_pa = st.columns(2)
                with col_pf:
                    st.markdown("**✅ Pontos Fortes:**")
                    for item in _dividir_pipe(v.get("pontos_fortes")):
                        st.markdown(f"- {item}")
                with col_pa:
                    st.markdown("**⚠️ Pontos de Atenção:**")
                    for item in _dividir_pipe(v.get("pontos_atencao")):
                        st.markdown(f"- {item}")

            with c_acao:
                st.markdown("**📄 Currículo Rápido**")
                pdf_bytes = gerar_pdf_cacheado(
                    perfil_json_atual,
                    v["titulo_vaga"] or "",
                    v["resumo_adaptado"] or "",
                    v["palavras_chave_ats"] or "",
                    v["projetos_prioritarios"] or "",
                    idioma="PT",
                )
                st.download_button(
                    "⬇️ Baixar CV (PT)",
                    data=pdf_bytes,
                    file_name=f"Curriculo_{slug_candidato}_{nome_empresa_limpo}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                    key=f"pdf_quick_{vid}",
                )

                st.divider()
                st.markdown("**Gerenciar Funil**")
                opcoes = ["Nova", "Candidatado", "Entrevista", "Descartada"]
                idx_atual = opcoes.index(v["status"]) if v["status"] in opcoes else 0
                novo_st = st.selectbox("Status", opcoes, index=idx_atual, key=f"st_{vid}")
                if novo_st != v["status"]:
                    atualizar_status(vid, novo_st)
                    st.rerun()

                if st.button("🗑️ Excluir", key=f"del_{vid}", use_container_width=True):
                    excluir_vaga(vid)
                    st.rerun()

        # ==========================================================
        # ABA 2: EDITOR RÁPIDO DO PDF + PRÉ-VISUALIZAÇÃO + MODO EN
        # ==========================================================
        with tab_pdf:
            st.caption(
                "Ajuste objetivo, resumo, palavras-chave e ordem dos 3 projetos antes de baixar o PDF — "
                "ou gere a versão completa traduzida em inglês (EN)."
            )
            todos_ids = [p.id for p in perfil.projetos if p.id]
            iniciais_raw = _dividir_pipe(v.get("projetos_prioritarios"))
            iniciais_validos = [pid for pid in iniciais_raw if pid in todos_ids]
            for pid in todos_ids:
                if len(iniciais_validos) >= 3:
                    break
                if pid not in iniciais_validos:
                    iniciais_validos.append(pid)

            ed_titulo = st.text_input(
                "Objetivo / Título no CV",
                value=v["titulo_vaga"] or "",
                key=f"ed_tit_{vid}",
            )
            ed_resumo = st.text_area(
                "Resumo Profissional Adaptado",
                value=v["resumo_adaptado"] or "",
                height=95,
                key=f"ed_res_{vid}",
            )
            ed_ats = st.text_input(
                "Palavras-chave ATS (separadas por ' | ')",
                value=v["palavras_chave_ats"] or "",
                key=f"ed_ats_{vid}",
            )
            ed_projs = st.multiselect(
                "Projetos exibidos no CV (na ordem escolhida, até 3)",
                options=todos_ids,
                default=iniciais_validos[:3],
                max_selections=3,
                key=f"ed_proj_{vid}",
            )
            ed_projs_str = " | ".join(ed_projs)

            vaga_preview_pt = dict(v)
            vaga_preview_pt.update(
                {
                    "titulo_vaga": ed_titulo,
                    "resumo_adaptado": ed_resumo,
                    "palavras_chave_ats": ed_ats,
                    "projetos_prioritarios": ed_projs_str,
                }
            )

            pdf_pt_editado = gerar_pdf_cacheado(
                perfil_json_atual,
                ed_titulo,
                ed_resumo,
                ed_ats,
                ed_projs_str,
                idioma="PT",
            )

            b_sal, b_pt, b_en = st.columns(3)
            if b_sal.button("💾 Salvar Edição na Vaga", key=f"btn_save_pdf_{vid}", use_container_width=True):
                atualizar_edicao_pdf(vid, ed_titulo, ed_resumo, ed_ats, ed_projs_str)
                st.success("Alterações salvas nesta vaga!")
                st.rerun()

            b_pt.download_button(
                "⬇️ Baixar PDF (PT)",
                data=pdf_pt_editado,
                file_name=f"Curriculo_{slug_candidato}_{nome_empresa_limpo}_PT.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True,
                key=f"dl_pdf_pt_{vid}",
            )

            chave_en = f"cv_en_state_{vid}"
            if b_en.button("🌐 Traduzir CV para Inglês", key=f"btn_gen_en_{vid}", use_container_width=True):
                with st.spinner("Traduzindo currículo completo para inglês ATS..."):
                    try:
                        trad = traduzir_curriculo_para_en(vaga_preview_pt, perfil=perfil)
                        perfil_en, vaga_en = aplicar_traducao_en(perfil, trad, vaga_preview_pt)
                        pdf_en = gerar_curriculo_pdf_bytes(vaga_en, perfil=perfil_en, idioma="EN")
                        st.session_state[chave_en] = {
                            "perfil_en": perfil_en,
                            "vaga_en": vaga_en,
                            "pdf_en": pdf_en,
                        }
                    except Exception as err:
                        st.error(f"Erro ao traduzir currículo: {err}")

            if chave_en in st.session_state:
                dados_en = st.session_state[chave_en]
                st.download_button(
                    "🇺🇸 ⬇️ Baixar PDF em Inglês (EN)",
                    data=dados_en["pdf_en"],
                    file_name=f"Resume_{slug_candidato}_{nome_empresa_limpo}_EN.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    key=f"dl_pdf_en_{vid}",
                )

            ver_previa = st.checkbox(
                "👁️ Mostrar pré-visualização visual do currículo",
                value=False,
                key=f"chk_prev_{vid}",
            )
            if ver_previa:
                opcoes_prev = ["Português (PT)"] + (["Inglês (EN)"] if chave_en in st.session_state else [])
                escolha_prev = st.radio(
                    "Idioma da prévia",
                    opcoes_prev,
                    horizontal=True,
                    key=f"rad_prev_{vid}",
                )
                if escolha_prev == "Inglês (EN)" and chave_en in st.session_state:
                    html_cv = gerar_preview_html_curriculo(
                        st.session_state[chave_en]["vaga_en"],
                        perfil=st.session_state[chave_en]["perfil_en"],
                        idioma="EN",
                    )
                else:
                    html_cv = gerar_preview_html_curriculo(vaga_preview_pt, perfil=perfil, idioma="PT")
                components.html(html_cv, height=640, scrolling=True)

        # ==========================================================
        # ABA 3: COPILOTO DE FORMULÁRIO + CARTA & E-MAIL (PT / EN)
        # ==========================================================
        with tab_textos:
            st.markdown("#### ✍️ Copiloto de Formulário (Gupy / LinkedIn / Workday)")
            pergunta_usr = st.text_input(
                "Pergunta do recrutador / formulário",
                placeholder="Ex: Conte sobre um projeto técnico desafiador que você desenvolveu...",
                key=f"perg_{vid}",
            )
            if st.button("✨ Gerar Resposta Personalizada", key=f"btn_resp_{vid}"):
                if not pergunta_usr.strip():
                    st.warning("Digite ou cole a pergunta primeiro.")
                else:
                    with st.spinner("Redigindo resposta com base nos seus projetos..."):
                        try:
                            resp_form = responder_pergunta_formulario(
                                v["texto_original"], pergunta_usr, perfil=perfil
                            )
                            st.session_state[f"resp_out_{vid}"] = resp_form
                        except Exception as err:
                            st.error(f"Erro: {err}")

            if f"resp_out_{vid}" in st.session_state:
                st.code(st.session_state[f"resp_out_{vid}"], language=None)

            st.divider()
            st.markdown("#### ✉️ Carta de Apresentação & E-mail de Candidatura (PT / EN)")
            idioma_txt = st.radio(
                "Idioma de geração",
                ["PT", "EN"],
                horizontal=True,
                key=f"lang_txt_{vid}",
            )
            col_c, col_e = st.columns(2)
            if col_c.button("📝 Gerar Carta de Apresentação", key=f"btn_carta_{vid}", use_container_width=True):
                with st.spinner(f"Escrevendo carta de apresentação ({idioma_txt})..."):
                    try:
                        carta = gerar_carta_apresentacao(v["texto_original"], idioma=idioma_txt, perfil=perfil)
                        salvar_carta_ou_email(vid, carta=carta)
                        st.rerun()
                    except Exception as err:
                        st.error(f"Erro: {err}")

            if col_e.button("📧 Gerar E-mail de Candidatura", key=f"btn_email_{vid}", use_container_width=True):
                with st.spinner(f"Redigindo e-mail completo ({idioma_txt})..."):
                    try:
                        email_txt = gerar_email_candidatura(v["texto_original"], idioma=idioma_txt, perfil=perfil)
                        salvar_carta_ou_email(vid, email_texto=email_txt)
                        st.rerun()
                    except Exception as err:
                        st.error(f"Erro: {err}")

            if v.get("carta_apresentacao"):
                st.markdown("**📝 Carta de Apresentação salva:**")
                st.code(v["carta_apresentacao"], language=None)
            if v.get("email_candidatura"):
                st.markdown("**📧 E-mail de Candidatura salvo:**")
                st.code(v["email_candidatura"], language=None)

        # ==========================================================
        # ABA 4: AGENDA & FOLLOW-UP
        # ==========================================================
        with tab_agenda:
            st.caption("Controle datas de candidatura, entrevistas agendadas, contato do recrutador e follow-ups.")
            with st.form(f"form_agenda_{vid}"):
                ag1, ag2 = st.columns(2)
                dt_cand = ag1.text_input(
                    "Data da Candidatura (AAAA-MM-DD)",
                    value=v.get("data_candidatura") or "",
                    placeholder=date.today().isoformat(),
                )
                dt_ent = ag2.text_input(
                    "Data/Hora da Entrevista (AAAA-MM-DD HH:MM)",
                    value=v.get("data_entrevista") or "",
                    placeholder="2026-12-20 10:00",
                )
                contato = st.text_input(
                    "Contato do Recrutador (nome, LinkedIn ou e-mail)",
                    value=v.get("contato_recrutador") or "",
                )
                notas = st.text_area(
                    "Notas pessoais sobre o processo",
                    value=v.get("notas") or "",
                    height=85,
                )
                if st.form_submit_button("💾 Salvar Acompanhamento", type="primary"):
                    atualizar_acompanhamento(vid, dt_cand, dt_ent, contato, notas)
                    st.success("Acompanhamento atualizado!")
                    st.rerun()

            if v.get("ultimo_followup"):
                st.caption(f"Último follow-up registrado em: **{v['ultimo_followup']}**")

            f_col1, f_col2 = st.columns(2)
            if f_col1.button("💬 Gerar Mensagem de Follow-up com IA", key=f"btn_fu_{vid}", use_container_width=True):
                dias_passados = 7
                if v.get("data_candidatura"):
                    try:
                        dias_passados = max(1, (date.today() - date.fromisoformat(v["data_candidatura"][:10])).days)
                    except ValueError:
                        dias_passados = 7
                with st.spinner("Redigindo mensagem educada de follow-up..."):
                    try:
                        msg_fu = gerar_mensagem_followup(v, dias_passados, perfil=perfil)
                        st.session_state[f"fu_msg_{vid}"] = msg_fu
                    except Exception as err:
                        st.error(f"Erro: {err}")

            if f_col2.button("✅ Marcar Follow-up Enviado Hoje", key=f"btn_fu_ok_{vid}", use_container_width=True):
                registrar_followup(vid)
                st.success("Follow-up registrado para hoje!")
                st.rerun()

            if f"fu_msg_{vid}" in st.session_state:
                st.markdown("**Mensagem de follow-up sugerida:**")
                st.code(st.session_state[f"fu_msg_{vid}"], language=None)

        # ==========================================================
        # ABA 5: SIMULADOR DE ENTREVISTA (CHAT INTERATIVO + ROTEIRO)
        # ==========================================================
        with tab_entrevista:
            modo_ent = st.radio(
                "Modo de preparação",
                ["🤖 Chat Interativo com Avaliação", "📋 Roteiro Completo"],
                horizontal=True,
                key=f"modo_ent_{vid}",
            )

            if modo_ent == "🤖 Chat Interativo com Avaliação":
                historico = _carregar_chat(v.get("chat_entrevista"))
                c_start, c_reset = st.columns([2, 1])
                if not historico:
                    if c_start.button("▶️ Iniciar Simulação Interativa", type="primary", key=f"start_chat_{vid}"):
                        with st.spinner("Entrevistador preparando a primeira pergunta..."):
                            try:
                                abertura = iniciar_entrevista_interativa(v["texto_original"], perfil=perfil)
                                historico = [{"role": "interviewer", "content": abertura}]
                                salvar_chat_entrevista(vid, json.dumps(historico, ensure_ascii=False))
                                st.rerun()
                            except Exception as err:
                                st.error(f"Erro: {err}")
                    st.info("Inicie a simulação para receber 1 pergunta técnica por vez com nota e feedback detalhado.")
                else:
                    if c_reset.button("🔄 Reiniciar Simulação", key=f"reset_chat_{vid}"):
                        salvar_chat_entrevista(vid, "[]")
                        st.rerun()

                    for msg in historico:
                        role = msg.get("role")
                        if role == "interviewer":
                            with st.chat_message("assistant"):
                                st.markdown(msg.get("content", ""))
                        elif role == "candidate":
                            with st.chat_message("user"):
                                st.markdown(msg.get("content", ""))
                        elif role == "feedback":
                            nota = msg.get("nota", 0)
                            with st.container(border=True):
                                st.markdown(f"**📊 Avaliação da resposta — Nota: `{nota}/10`**")
                                pos = msg.get("pontos_positivos") or []
                                mel = msg.get("pontos_melhoria") or []
                                if pos:
                                    st.markdown("**✅ Pontos positivos:** " + " • ".join(pos))
                                if mel:
                                    st.markdown("**🛠️ Como melhorar:** " + " • ".join(mel))
                                if msg.get("resposta_modelo"):
                                    st.markdown(f"**💡 Resposta modelo:** {msg['resposta_modelo']}")

                    resposta_cand = st.text_area(
                        "Sua resposta ao entrevistador",
                        placeholder="Explique sua solução citando tecnologias e resultados reais...",
                        height=100,
                        key=f"resp_chat_{vid}",
                    )
                    if st.button("📨 Enviar Resposta e Receber Feedback", type="primary", key=f"send_chat_{vid}"):
                        if not resposta_cand.strip():
                            st.warning("Escreva sua resposta antes de enviar.")
                        else:
                            with st.spinner("Avaliando sua resposta e preparando a próxima pergunta..."):
                                try:
                                    aval = avaliar_resposta_entrevista(
                                        v["texto_original"], historico, resposta_cand.strip(), perfil=perfil
                                    )
                                    historico.append({"role": "candidate", "content": resposta_cand.strip()})
                                    historico.append(
                                        {
                                            "role": "feedback",
                                            "nota": aval.nota,
                                            "pontos_positivos": aval.pontos_positivos,
                                            "pontos_melhoria": aval.pontos_melhoria,
                                            "resposta_modelo": aval.resposta_modelo,
                                        }
                                    )
                                    historico.append({"role": "interviewer", "content": aval.proxima_pergunta})
                                    salvar_chat_entrevista(vid, json.dumps(historico, ensure_ascii=False))
                                    st.rerun()
                                except Exception as err:
                                    st.error(f"Erro: {err}")

            else:
                if st.button("🎤 Gerar / Atualizar Roteiro de Entrevista", key=f"btn_ent_{vid}"):
                    with st.spinner("Preparando perguntas técnicas e dicas..."):
                        try:
                            roteiro = gerar_roteiro_entrevista(v["texto_original"], perfil=perfil)
                            salvar_roteiro_entrevista(vid, roteiro)
                            st.rerun()
                        except Exception as err:
                            st.error(f"Erro: {err}")

                if v["roteiro_entrevista"]:
                    st.markdown(v["roteiro_entrevista"])
                else:
                    st.info("Clique no botão acima para gerar perguntas técnicas prováveis e dicas de resposta para esta vaga.")
