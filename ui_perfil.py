from __future__ import annotations

import json
import streamlit as st

from pdf_builder import gerar_curriculo_pdf_bytes
from profile_manager import (
    Competencias,
    Experiencia,
    Formacao,
    PerfilCandidato,
    Projeto,
    RegrasTriagem,
    nome_arquivo_seguro,
    salvar_perfil,
)


def _persistir_e_recarregar(perfil: PerfilCandidato, mensagem: str) -> None:
    salvar_perfil(perfil)
    st.cache_data.clear()
    st.session_state["perfil_msg_sucesso"] = mensagem
    st.rerun()


def render_aba_perfil(perfil: PerfilCandidato) -> None:
    st.subheader("👤 Perfil & Currículo (Fonte Única de Verdade)")
    st.caption(
        "Tudo que você editar aqui é salvo em `perfil.json`, sincronizado com `curriculo.txt` "
        "e usado automaticamente na triagem da IA, nos formulários, nas entrevistas e no PDF."
    )

    if msg := st.session_state.pop("perfil_msg_sucesso", None):
        st.success(msg)

    # Barra de ações rápidas (PDF padrão + Exportar / Importar JSON)
    a1, a2, a3 = st.columns([2, 2, 3])
    slug_candidato = nome_arquivo_seguro(perfil.nome)
    pdf_padrao = gerar_curriculo_pdf_bytes({}, perfil=perfil)
    a1.download_button(
        "📄 Baixar CV Padrão (PDF)",
        data=pdf_padrao,
        file_name=f"Curriculo_{slug_candidato}_Padrao.pdf",
        mime="application/pdf",
        use_container_width=True,
    )
    a2.download_button(
        "⬇️ Exportar perfil.json",
        data=json.dumps(perfil.model_dump(), indent=2, ensure_ascii=False).encode("utf-8"),
        file_name="perfil.json",
        mime="application/json",
        use_container_width=True,
    )
    with a3.popover("⬆️ Importar perfil.json", use_container_width=True):
        arquivo_json = st.file_uploader("Selecione um arquivo perfil.json", type=["json"], key="upload_perfil_json")
        if arquivo_json is not None and st.button("Aplicar JSON importado", type="primary", use_container_width=True):
            try:
                novo_perfil = PerfilCandidato.model_validate_json(arquivo_json.getvalue().decode("utf-8"))
                _persistir_e_recarregar(novo_perfil, "Perfil importado e salvo com sucesso!")
            except Exception as err:
                st.error(f"JSON inválido: {err}")

    st.divider()

    sub_dados, sub_exp, sub_form, sub_proj, sub_comp = st.tabs(
        [
            "🪪 Dados & Triagem",
            f"💼 Experiências ({len(perfil.experiencias)})",
            f"🎓 Formação ({len(perfil.formacoes)})",
            f"🚀 Projetos ({len(perfil.projetos)})",
            "🛠️ Competências & Cursos",
        ]
    )

    # --- SUB-ABA 1: DADOS PESSOAIS E REGRAS DE TRIAGEM ---
    with sub_dados:
        with st.form("form_dados_pessoais"):
            c1, c2 = st.columns(2)
            nome = c1.text_input("Nome completo", value=perfil.nome)
            cidade_uf = c2.text_input("Cidade, UF (cabeçalho do CV)", value=perfil.cidade_uf)
            telefone = c1.text_input("Telefone", value=perfil.telefone)
            email = c2.text_input("E-mail", value=perfil.email)
            github = c1.text_input("GitHub", value=perfil.github)
            linkedin = c2.text_input("LinkedIn", value=perfil.linkedin)

            objetivo_padrao = st.text_input("Objetivo profissional padrão", value=perfil.objetivo_padrao)
            resumo_padrao = st.text_area("Resumo profissional padrão", value=perfil.resumo_padrao, height=95)

            st.markdown("#### 🎯 Regras de Triagem da IA")
            r1, r2 = st.columns(2)
            reg_cidade = r1.text_input("Localidade base para triagem", value=perfil.regras_triagem.cidade_uf)
            reg_turnos = r2.text_input("Turnos disponíveis", value=perfil.regras_triagem.turnos_disponiveis)
            reg_remoto = st.checkbox("Aceita vagas remotas", value=perfil.regras_triagem.aceita_remoto)
            reg_restricao = st.text_area(
                "Restrições de horário / observações para a IA",
                value=perfil.regras_triagem.restricao_turno,
                height=75,
            )
            trilhas_texto = st.text_input(
                "Trilhas alvo (separadas por vírgula)",
                value=", ".join(perfil.regras_triagem.trilhas_alvo),
            )

            if st.form_submit_button("💾 Salvar Dados & Regras", type="primary"):
                trilhas = [t.strip() for t in trilhas_texto.split(",") if t.strip()]
                atualizado = perfil.model_copy(
                    update={
                        "nome": nome.strip(),
                        "cidade_uf": cidade_uf.strip(),
                        "telefone": telefone.strip(),
                        "email": email.strip(),
                        "github": github.strip(),
                        "linkedin": linkedin.strip(),
                        "objetivo_padrao": objetivo_padrao.strip(),
                        "resumo_padrao": resumo_padrao.strip(),
                        "regras_triagem": RegrasTriagem(
                            cidade_uf=reg_cidade.strip(),
                            aceita_remoto=reg_remoto,
                            turnos_disponiveis=reg_turnos.strip(),
                            restricao_turno=reg_restricao.strip(),
                            trilhas_alvo=trilhas or ["Desenvolvimento", "Suporte e Infra", "Cibersegurança", "TI Geral"],
                        ),
                    }
                )
                _persistir_e_recarregar(atualizado, "Dados pessoais e regras de triagem salvos!")

    # --- SUB-ABA 2: EXPERIÊNCIAS ---
    with sub_exp:
        for idx, exp in enumerate(perfil.experiencias):
            titulo_exp = f"{exp.cargo or 'Cargo'} — {exp.empresa or 'Empresa'} ({exp.periodo})"
            with st.expander(titulo_exp, expanded=(idx == 0)):
                with st.form(f"form_exp_{idx}"):
                    e1, e2 = st.columns(2)
                    emp = e1.text_input("Empresa", value=exp.empresa)
                    loc = e2.text_input("Local", value=exp.local)
                    car = e1.text_input("Cargo", value=exp.cargo)
                    per = e2.text_input("Período", value=exp.periodo)
                    ativs = st.text_area(
                        "Atividades (uma por linha)",
                        value="\n".join(exp.atividades),
                        height=115,
                    )
                    b1, b2 = st.columns([3, 1])
                    salvar_click = b1.form_submit_button("💾 Salvar Experiência", type="primary", use_container_width=True)
                    remover_click = b2.form_submit_button("🗑️ Remover", use_container_width=True)

                    if salvar_click:
                        novas = list(perfil.experiencias)
                        novas[idx] = Experiencia(
                            empresa=emp.strip(),
                            local=loc.strip(),
                            cargo=car.strip(),
                            periodo=per.strip(),
                            atividades=[ln.strip().lstrip("- ") for ln in ativs.splitlines() if ln.strip()],
                        )
                        _persistir_e_recarregar(perfil.model_copy(update={"experiencias": novas}), "Experiência atualizada!")
                    elif remover_click:
                        novas = [x for i, x in enumerate(perfil.experiencias) if i != idx]
                        _persistir_e_recarregar(perfil.model_copy(update={"experiencias": novas}), "Experiência removida!")

        with st.expander("➕ Adicionar Nova Experiência"):
            with st.form("form_nova_exp"):
                e1, e2 = st.columns(2)
                emp = e1.text_input("Empresa", placeholder="Ex: Empresa de Tecnologia Ltda")
                loc = e2.text_input("Local", placeholder="Ex: Belém, PA")
                car = e1.text_input("Cargo", placeholder="Ex: Estagiário de Desenvolvimento")
                per = e2.text_input("Período", placeholder="Ex: Jan/2027 - Atual")
                ativs = st.text_area("Atividades (uma por linha)", height=100)
                if st.form_submit_button("➕ Adicionar Experiência", type="primary"):
                    if not emp.strip() or not car.strip():
                        st.warning("Preencha pelo menos Empresa e Cargo.")
                    else:
                        novas = list(perfil.experiencias) + [
                            Experiencia(
                                empresa=emp.strip(),
                                local=loc.strip(),
                                cargo=car.strip(),
                                periodo=per.strip(),
                                atividades=[ln.strip().lstrip("- ") for ln in ativs.splitlines() if ln.strip()],
                            )
                        ]
                        _persistir_e_recarregar(perfil.model_copy(update={"experiencias": novas}), "Nova experiência adicionada!")

    # --- SUB-ABA 3: FORMAÇÃO ACADÊMICA ---
    with sub_form:
        for idx, form in enumerate(perfil.formacoes):
            with st.expander(f"{form.curso or 'Curso'} — {form.instituicao or 'Instituição'}", expanded=(idx == 0)):
                with st.form(f"form_acad_{idx}"):
                    f1, f2 = st.columns(2)
                    inst = f1.text_input("Instituição", value=form.instituicao)
                    loc = f2.text_input("Local", value=form.local)
                    curso = st.text_input("Curso", value=form.curso)
                    det = st.text_input("Detalhes (ingresso, previsão, turno)", value=form.detalhes)
                    b1, b2 = st.columns([3, 1])
                    salvar_click = b1.form_submit_button("💾 Salvar Formação", type="primary", use_container_width=True)
                    remover_click = b2.form_submit_button("🗑️ Remover", use_container_width=True)

                    if salvar_click:
                        novas = list(perfil.formacoes)
                        novas[idx] = Formacao(
                            instituicao=inst.strip(),
                            local=loc.strip(),
                            curso=curso.strip(),
                            detalhes=det.strip(),
                        )
                        _persistir_e_recarregar(perfil.model_copy(update={"formacoes": novas}), "Formação atualizada!")
                    elif remover_click:
                        novas = [x for i, x in enumerate(perfil.formacoes) if i != idx]
                        _persistir_e_recarregar(perfil.model_copy(update={"formacoes": novas}), "Formação removida!")

        with st.expander("➕ Adicionar Nova Formação"):
            with st.form("form_nova_acad"):
                f1, f2 = st.columns(2)
                inst = f1.text_input("Instituição", placeholder="Ex: Universidade da Amazônia (UNAMA)")
                loc = f2.text_input("Local", placeholder="Ex: Belém, PA")
                curso = st.text_input("Curso", placeholder="Ex: Pós-graduação em Engenharia de Software")
                det = st.text_input("Detalhes", placeholder="Ex: 2028 - 2029")
                if st.form_submit_button("➕ Adicionar Formação", type="primary"):
                    if not inst.strip() or not curso.strip():
                        st.warning("Preencha pelo menos Instituição e Curso.")
                    else:
                        novas = list(perfil.formacoes) + [
                            Formacao(
                                instituicao=inst.strip(),
                                local=loc.strip(),
                                curso=curso.strip(),
                                detalhes=det.strip(),
                            )
                        ]
                        _persistir_e_recarregar(perfil.model_copy(update={"formacoes": novas}), "Nova formação adicionada!")

    # --- SUB-ABA 4: PROJETOS DO PORTFÓLIO ---
    with sub_proj:
        st.caption(
            "A IA escolhe os 3 projetos mais relevantes desta lista para destacar no topo do PDF de cada vaga."
        )
        for idx, proj in enumerate(perfil.projetos):
            with st.expander(f"{proj.id or 'Projeto'} — {proj.titulo}", expanded=(idx == 0)):
                with st.form(f"form_proj_{idx}"):
                    p1, p2 = st.columns([1, 2])
                    pid = p1.text_input("ID curto (usado pela IA)", value=proj.id)
                    ptit = p2.text_input("Título exibido no PDF", value=proj.titulo)
                    pstack = st.text_input("Stack / Tecnologias", value=proj.stack)
                    pdesc = st.text_area("Descrição", value=proj.descricao, height=90)
                    b1, b2 = st.columns([3, 1])
                    salvar_click = b1.form_submit_button("💾 Salvar Projeto", type="primary", use_container_width=True)
                    remover_click = b2.form_submit_button("🗑️ Remover", use_container_width=True)

                    if salvar_click:
                        novos = list(perfil.projetos)
                        novos[idx] = Projeto(
                            id=pid.strip() or ptit.strip().split()[0],
                            titulo=ptit.strip(),
                            stack=pstack.strip(),
                            descricao=pdesc.strip(),
                        )
                        _persistir_e_recarregar(perfil.model_copy(update={"projetos": novos}), "Projeto atualizado!")
                    elif remover_click:
                        novos = [x for i, x in enumerate(perfil.projetos) if i != idx]
                        _persistir_e_recarregar(perfil.model_copy(update={"projetos": novos}), "Projeto removido!")

        with st.expander("➕ Adicionar Novo Projeto"):
            with st.form("form_novo_proj"):
                p1, p2 = st.columns([1, 2])
                pid = p1.text_input("ID curto", placeholder="Ex: TriagemVagas")
                ptit = p2.text_input("Título exibido no PDF", placeholder="Ex: TriagemVagas — Copiloto de Candidaturas com IA")
                pstack = st.text_input("Stack / Tecnologias", placeholder="Ex: Python, Streamlit, Gemini API, SQLite, FPDF2")
                pdesc = st.text_area("Descrição", height=90)
                if st.form_submit_button("➕ Adicionar Projeto", type="primary"):
                    if not pid.strip() or not ptit.strip():
                        st.warning("Preencha pelo menos ID curto e Título.")
                    else:
                        novos = list(perfil.projetos) + [
                            Projeto(
                                id=pid.strip(),
                                titulo=ptit.strip(),
                                stack=pstack.strip(),
                                descricao=pdesc.strip(),
                            )
                        ]
                        _persistir_e_recarregar(perfil.model_copy(update={"projetos": novos}), "Novo projeto adicionado!")

    # --- SUB-ABA 5: COMPETÊNCIAS, CURSOS E ADICIONAIS ---
    with sub_comp:
        with st.form("form_competencias"):
            comp = perfil.competencias
            ling = st.text_area("Linguagens e Frameworks", value=comp.linguagens_frameworks, height=80)
            infra = st.text_area("Bancos, Cloud e Infraestrutura", value=comp.bancos_cloud_infra, height=80)
            seg = st.text_area("Segurança", value=comp.seguranca, height=68)
            cursos = st.text_area("Cursos e Certificações", value=comp.cursos, height=80)
            idiomas = st.text_input("Idiomas", value=comp.idiomas)
            adicionais = st.text_input("Informações adicionais", value=comp.adicionais)

            if st.form_submit_button("💾 Salvar Competências", type="primary"):
                atualizado = perfil.model_copy(
                    update={
                        "competencias": Competencias(
                            linguagens_frameworks=ling.strip(),
                            bancos_cloud_infra=infra.strip(),
                            seguranca=seg.strip(),
                            cursos=cursos.strip(),
                            idiomas=idiomas.strip(),
                            adicionais=adicionais.strip(),
                        )
                    }
                )
                _persistir_e_recarregar(atualizado, "Competências e cursos salvos!")
