import csv
import io
import tkinter as tk
import unicodedata
import streamlit as st

from database import (
    buscar_por_hash,
    gerar_hash,
    init_db,
    listar_vagas,
    proximas_entrevistas,
    salvar_vaga,
    vagas_pendentes_followup,
)
from engine import analisar_com_ia, extrair_link
from ingestor_email import (
    buscar_alertas_email,
    limpar_token_gmail,
    salvar_credenciais_gmail_json,
    status_configuracao_gmail,
)
from profile_manager import (
    PerfilCandidato,
    carregar_perfil,
    nome_arquivo_seguro,
    nome_curto,
)
from scraper import extrair_vaga_por_url
from ui_analytics import render_aba_analytics
from ui_perfil import render_aba_perfil
from ui_vaga_detalhes import render_card_vaga

perfil = carregar_perfil()

st.set_page_config(
    page_title=f"Copiloto de Vagas TI - {nome_curto(perfil.nome)}",
    page_icon="🎯",
    layout="wide",
)

init_db()


def _normalizar(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).strip().lower()


def ler_clipboard() -> str:
    try:
        r = tk.Tk()
        r.withdraw()
        texto = r.clipboard_get()
        r.destroy()
        return texto
    except Exception:
        return ""


def processar_vaga(
    texto_vaga: str,
    perfil_atual: PerfilCandidato,
    link_manual: str = "",
    silencioso: bool = False,
) -> bool:
    if not texto_vaga.strip():
        if not silencioso:
            st.warning("Nenhum texto encontrado.")
        return False

    h = gerar_hash(texto_vaga)
    existente = buscar_por_hash(h)
    if existente:
        if not silencioso:
            st.info(
                f"Vaga já analisada antes: **{existente['titulo_vaga']}** ({existente['score_aderencia']}%)."
            )
        return False

    try:
        analise = analisar_com_ia(texto_vaga, perfil=perfil_atual)
        link_final = extrair_link(texto_vaga, link_manual)
        salvar_vaga(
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
                "texto_original": texto_vaga.strip(),
                "bolsa_ou_salario": analise.bolsa_ou_salario,
                "beneficios": " | ".join(analise.beneficios),
                "carga_horaria": analise.carga_horaria,
                "red_flags": " | ".join(analise.red_flags),
            }
        )
        return True
    except Exception as e:
        if not silencioso:
            st.error(f"Erro ao analisar: {e}")
        return False


st.title("🎯 Copiloto Inteligente de Candidaturas em TI")
st.caption(
    f"Perfil ativo: **{perfil.nome}** ({perfil.regras_triagem.cidade_uf}) • "
    "Triagem com IA • Scraping URL • PDF PT/EN • Follow-up • Chat de Entrevista • Analytics"
)

# --- BARRA LATERAL ---
with st.sidebar:
    st.header("⚡ Entrada Rápida de Vagas")

    if st.button("📋 Colar do Ctrl+C e Analisar", type="primary", use_container_width=True):
        clip = ler_clipboard()
        if not clip.strip():
            st.warning("Área de transferência vazia ou sem texto.")
        else:
            with st.spinner("Analisando vaga copiada..."):
                if processar_vaga(clip, perfil):
                    st.success("Vaga analisada e salva!")
                    st.rerun()

    st.subheader("🔗 Importar por Link (Scraping)")
    url_scrape = st.text_input("URL pública da vaga", placeholder="https://empresa.gupy.io/jobs/...")
    if st.button("🌐 Buscar e Analisar URL", use_container_width=True):
        if not url_scrape.strip():
            st.warning("Cole a URL da vaga primeiro.")
        else:
            with st.spinner("Buscando página da vaga e analisando com IA..."):
                try:
                    resultado = extrair_vaga_por_url(url_scrape)
                    if processar_vaga(resultado.texto, perfil, link_manual=resultado.url):
                        st.success(f"Vaga extraída ({resultado.origem}) e salva!")
                        st.rerun()
                except Exception as err:
                    st.error(str(err))

    gmail_st = status_configuracao_gmail()
    modo_opcoes = {
        "Automático (API HTTPS → IMAP)": "auto",
        "Gmail API (HTTPS porta 443)": "api",
        "IMAP (porta 993)": "imap",
    }
    modo_label = st.session_state.get("gmail_modo_label", "Automático (API HTTPS → IMAP)")
    modo_escolhido = modo_opcoes.get(modo_label, "auto")

    if st.button("📧 Importar Alertas do Gmail", use_container_width=True):
        with st.spinner("Lendo alertas de vagas recentes no Gmail..."):
            try:
                emails = buscar_alertas_email(limite=6, modo=modo_escolhido)
                novas = 0
                for item in emails:
                    if processar_vaga(item["texto"], perfil, silencioso=True):
                        novas += 1
                st.success(f"{len(emails)} alerta(s) lido(s), {novas} vaga(s) nova(s) adicionada(s)!")
                if novas > 0:
                    st.rerun()
            except Exception as err:
                st.error(str(err))

    if msg_gmail := st.session_state.pop("gmail_msg_sucesso", None):
        st.success(msg_gmail)

    with st.expander("⚙️ Configurar Gmail (HTTPS / IMAP)"):
        st.selectbox(
            "Modo de conexão",
            list(modo_opcoes.keys()),
            key="gmail_modo_label",
        )
        if gmail_st["api_pronta"]:
            txt_tok = "autorizado" if gmail_st["token_ativo"] else "aguardando 1º login no navegador"
            st.caption(f"✅ Gmail API HTTPS: pronto ({txt_tok})")
        else:
            st.caption("⚪ Gmail API HTTPS: envie `gmail_credentials.json` abaixo")
        if gmail_st["imap_pronto"]:
            st.caption("✅ IMAP (.env): configurado")

        up_creds = st.file_uploader(
            "Enviar gmail_credentials.json (OAuth Desktop)",
            type=["json"],
            key="upload_gmail_oauth",
        )
        if up_creds is not None and st.button(
            "💾 Salvar Credenciais Gmail API",
            key="btn_save_gmail_creds",
            use_container_width=True,
        ):
            try:
                salvar_credenciais_gmail_json(up_creds.getvalue())
                st.session_state["gmail_msg_sucesso"] = (
                    "Credenciais salvas! Clique em 'Importar Alertas do Gmail' para autorizar no navegador."
                )
                st.rerun()
            except Exception as err:
                st.error(str(err))

        if gmail_st["token_ativo"]:
            if st.button(
                "🔄 Desconectar conta Gmail API",
                key="btn_reset_gmail_tok",
                use_container_width=True,
            ):
                limpar_token_gmail()
                st.session_state["gmail_msg_sucesso"] = (
                    "Token removido. No próximo clique será solicitada nova autorização."
                )
                st.rerun()

    st.divider()
    st.subheader("Colar manualmente")
    link_input = st.text_input("Link da vaga (opcional)", placeholder="https://...")
    texto_input = st.text_area("Descrição da vaga", height=160)
    if st.button("🚀 Analisar Texto Manual", use_container_width=True):
        with st.spinner("Analisando vaga..."):
            if processar_vaga(texto_input, perfil, link_input):
                st.success("Vaga salva!")
                st.rerun()

vagas = listar_vagas()

aba_vagas, aba_analytics, aba_perfil = st.tabs(
    ["🎯 Painel de Vagas", "📈 Analytics & Gaps", "👤 Meu Perfil & Currículo"]
)

with aba_perfil:
    render_aba_perfil(perfil)

with aba_analytics:
    render_aba_analytics(vagas, perfil)

with aba_vagas:
    # --- ALERTAS DE AGENDA E FOLLOW-UP ---
    entrevistas_agendadas = proximas_entrevistas()
    if entrevistas_agendadas:
        resumo_ent = " • ".join(
            f"**{e['titulo_vaga']}** ({e['empresa']}) em `{e['data_entrevista']}`"
            for e in entrevistas_agendadas[:3]
        )
        st.info(f"📅 **Próximas entrevistas:** {resumo_ent}")

    pendentes_fu = vagas_pendentes_followup(dias=7)
    if pendentes_fu:
        nomes_fu = ", ".join(
            f"{p['titulo_vaga']} ({p['empresa']} — {p['dias_sem_resposta']}d)"
            for p in pendentes_fu[:3]
        )
        st.warning(
            f"🔔 **{len(pendentes_fu)} vaga(s) candidatada(s) há 7+ dias sem follow-up:** {nomes_fu}. "
            "Abra a aba *Agenda & Follow-up* da vaga para gerar uma mensagem educada."
        )

    # --- MÉTRICAS ---
    col1, col2, col3, col4 = st.columns(4)
    total = len(vagas)
    alta_aderencia = sum(1 for v in vagas if v["score_aderencia"] >= 75 and v["compativel_horario_local"] == 1)
    candidatadas = sum(1 for v in vagas if v["status"] == "Candidatado")
    entrevistas = sum(1 for v in vagas if v["status"] == "Entrevista")

    col1.metric("Vagas Analisadas", total)
    col2.metric("Alta Aderência (≥75%)", alta_aderencia)
    col3.metric("Candidaturas Enviadas", candidatadas)
    col4.metric("Em Entrevista", entrevistas)

    st.divider()

    if not vagas:
        st.info(
            "Copie uma vaga no navegador (Ctrl+C), cole o link em 'Importar por Link' ou use a extensão do navegador!"
        )
    else:
        perfil_json_atual = perfil.model_dump_json()
        slug_candidato = nome_arquivo_seguro(nome_curto(perfil.nome))
        trilhas_disponiveis = perfil.regras_triagem.trilhas_alvo or [
            "Desenvolvimento",
            "Suporte e Infra",
            "Cibersegurança",
            "TI Geral",
        ]

        # --- FILTROS E CSV ---
        f1, f2, f3, f4 = st.columns([2, 2, 2, 2])
        filtro_status = f1.selectbox("Status", ["Todos", "Nova", "Candidatado", "Entrevista", "Descartada"])
        filtro_trilha = f2.selectbox("Trilha", ["Todas", *trilhas_disponiveis])
        min_score = f3.slider("Score mínimo (%)", 0, 100, 0)

        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow([
            "Score", "Status", "Trilha", "Titulo", "Empresa", "Local/Modelo",
            "Compativel", "Bolsa/Salario", "Carga Horaria", "Red Flags",
            "Data Candidatura", "Data Entrevista", "Contato Recrutador",
            "Link", "Palavras ATS", "Projetos Prioritarios", "Mensagem",
        ])
        for v in vagas:
            vd = dict(v)
            writer.writerow([
                vd["score_aderencia"], vd["status"], vd["trilha"], vd["titulo_vaga"],
                vd["empresa"], vd["local_e_modelo"], "Sim" if vd["compativel_horario_local"] else "Nao",
                vd.get("bolsa_ou_salario", ""), vd.get("carga_horaria", ""), vd.get("red_flags", ""),
                vd.get("data_candidatura", ""), vd.get("data_entrevista", ""), vd.get("contato_recrutador", ""),
                vd["link"], vd["palavras_chave_ats"], vd["projetos_prioritarios"], vd["mensagem_candidatura"],
            ])

        f4.write("")
        f4.download_button(
            "📥 Exportar CSV",
            data=buffer.getvalue().encode("utf-8-sig"),
            file_name=f"funil_vagas_{slug_candidato.lower()}.csv",
            mime="text/csv",
            use_container_width=True,
        )

        filtradas = [
            v for v in vagas
            if (filtro_status == "Todos" or v["status"] == filtro_status)
            and (filtro_trilha == "Todas" or _normalizar(v["trilha"]) == _normalizar(filtro_trilha))
            and v["score_aderencia"] >= min_score
        ]

        st.subheader(f"Vagas Encontradas ({len(filtradas)})")

        for v in filtradas:
            render_card_vaga(v, perfil, perfil_json_atual, slug_candidato)
