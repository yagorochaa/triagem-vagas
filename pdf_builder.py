from __future__ import annotations

import html
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from profile_manager import (
    Competencias,
    Experiencia,
    Formacao,
    PerfilCandidato,
    Projeto,
    carregar_perfil,
)

ROTULOS = {
    "PT": {
        "sec_objetivo": "Resumo Profissional",
        "lbl_objetivo": "Objetivo",
        "sec_exp": "Experiência Profissional",
        "sec_form": "Formação Acadêmica",
        "sec_proj": "Projetos Relevantes em Tecnologia",
        "sec_comp": "Competências Técnicas e Certificações",
        "lbl_stack": "Stack",
        "lbl_ats": "Destaques para a vaga",
        "lbl_ling": "Linguagens e Frameworks",
        "lbl_infra": "Bancos, Cloud e Infraestrutura",
        "lbl_seg": "Segurança",
        "lbl_cursos": "Cursos e Certificações",
        "lbl_idiomas": "Idiomas",
        "lbl_adic": "Adicionais",
    },
    "EN": {
        "sec_objetivo": "Professional Summary",
        "lbl_objetivo": "Target Role",
        "sec_exp": "Professional Experience",
        "sec_form": "Education",
        "sec_proj": "Relevant Technical Projects",
        "sec_comp": "Technical Skills & Certifications",
        "lbl_stack": "Tech Stack",
        "lbl_ats": "Key Role Highlights",
        "lbl_ling": "Languages & Frameworks",
        "lbl_infra": "Databases, Cloud & Infrastructure",
        "lbl_seg": "Security",
        "lbl_cursos": "Courses & Certifications",
        "lbl_idiomas": "Languages",
        "lbl_adic": "Additional Information",
    },
}

# Paleta executiva limpa (ATS-friendly)
COR_PRIMARIA = (22, 50, 92)       # Azul marinho corporativo
COR_TEXTO = (32, 36, 42)          # Grafite escuro (mais suave que preto puro)
COR_MUTED = (95, 104, 118)        # Cinza ardósia para datas/stacks/contato
COR_LINHA = (195, 206, 222)       # Linha divisória fina e elegante
COR_CAIXA_BG = (242, 246, 252)    # Fundo suave para destaque ATS


def _limpar(texto: str) -> str:
    # Garante compatibilidade total com fontes padrão PDF (Latin-1) sem quebrar caracteres
    substituicoes = {
        "—": "-",
        "–": "-",
        "•": "\xb7",
        "“": '"',
        "”": '"',
        "’": "'",
        "‘": "'",
        "…": "...",
    }
    texto = texto or ""
    for k, v in substituicoes.items():
        texto = texto.replace(k, v)
    return texto.encode("latin-1", "replace").decode("latin-1")


def _normalizar_url(link: str) -> str:
    limpo = (link or "").strip()
    if not limpo:
        return ""
    if limpo.startswith(("http://", "https://", "mailto:")):
        return limpo
    return f"https://{limpo}"


def _ordenar_projetos(projetos: list[Projeto], nomes_prioritarios_raw: str) -> list[Projeto]:
    if not projetos:
        return []
    nomes_prioritarios = [
        p.strip().lower() for p in (nomes_prioritarios_raw or "").split("|") if p.strip()
    ]
    escolhidos: list[Projeto] = []
    usados: set[int] = set()

    for alvo in nomes_prioritarios:
        for idx, proj in enumerate(projetos):
            if idx in usados:
                continue
            ident = (proj.id or "").lower()
            titulo = (proj.titulo or "").lower()
            if (ident and (ident in alvo or alvo in ident)) or (alvo and alvo in titulo):
                escolhidos.append(proj)
                usados.add(idx)
                break

    for idx, proj in enumerate(projetos):
        if idx not in usados:
            escolhidos.append(proj)

    return escolhidos


def aplicar_traducao_en(
    perfil_base: PerfilCandidato,
    traducao: Any,
    vaga_base: dict,
) -> tuple[PerfilCandidato, dict]:
    perfil_en = perfil_base.model_copy(
        update={
            "objetivo_padrao": traducao.objetivo,
            "resumo_padrao": traducao.resumo_adaptado,
            "experiencias": [
                Experiencia(**e.model_dump()) for e in traducao.experiencias
            ],
            "formacoes": [Formacao(**f.model_dump()) for f in traducao.formacoes],
            "projetos": [Projeto(**p.model_dump()) for p in traducao.projetos],
            "competencias": Competencias(
                linguagens_frameworks=traducao.linguagens_frameworks,
                bancos_cloud_infra=traducao.bancos_cloud_infra,
                seguranca=traducao.seguranca,
                cursos=traducao.cursos,
                idiomas=traducao.idiomas,
                adicionais=traducao.adicionais,
            ),
        }
    )
    vaga_en = dict(vaga_base)
    vaga_en["titulo_vaga"] = traducao.objetivo
    vaga_en["resumo_adaptado"] = traducao.resumo_adaptado
    vaga_en["palavras_chave_ats"] = traducao.palavras_chave_ats
    return perfil_en, vaga_en


def _render_linha_duas_colunas(
    pdf: FPDF,
    esquerda: str,
    direita: str,
    fonte_esq: tuple[str, str, float],
    cor_esq: tuple[int, int, int],
    fonte_dir: tuple[str, str, float],
    cor_dir: tuple[int, int, int],
    altura: float = 4.6,
) -> None:
    """Renderiza título à esquerda e data/local alinhados à direita na mesma linha sem colisão."""
    esq_txt = _limpar(esquerda)
    dir_txt = _limpar(direita)

    if not dir_txt:
        pdf.set_font(*fonte_esq)
        pdf.set_text_color(*cor_esq)
        pdf.multi_cell(pdf.epw, altura, esq_txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        return

    pdf.set_font(*fonte_dir)
    largura_dir = min(pdf.get_string_width(dir_txt) + 3.0, pdf.epw * 0.42)
    largura_esq = pdf.epw - largura_dir - 2.0

    y_inicio = pdf.get_y()
    x_inicio = pdf.l_margin

    # Texto à esquerda (pode quebrar se for muito longo)
    pdf.set_xy(x_inicio, y_inicio)
    pdf.set_font(*fonte_esq)
    pdf.set_text_color(*cor_esq)
    pdf.multi_cell(largura_esq, altura, esq_txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    y_fim_esq = pdf.get_y()

    # Texto à direita alinhado ao topo da mesma linha
    pdf.set_xy(x_inicio + largura_esq + 2.0, y_inicio)
    pdf.set_font(*fonte_dir)
    pdf.set_text_color(*cor_dir)
    pdf.cell(largura_dir, altura, dir_txt, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    y_fim_dir = pdf.get_y()

    pdf.set_xy(x_inicio, max(y_fim_esq, y_fim_dir))


def _render_bullet(pdf: FPDF, texto: str, altura: float = 4.15) -> None:
    """Renderiza bullet com recuo suspenso (hanging indent) limpo."""
    limpo = _limpar(texto.strip().lstrip("- ").lstrip("• "))
    if not limpo:
        return

    x_base = pdf.l_margin
    y_atual = pdf.get_y()
    recuo = 4.2

    pdf.set_xy(x_base + 1.0, y_atual)
    pdf.set_font("Helvetica", "B", 8.8)
    pdf.set_text_color(*COR_PRIMARIA)
    pdf.cell(3.0, altura, "\xb7")

    pdf.set_xy(x_base + recuo, y_atual)
    pdf.set_font("Helvetica", "", 8.65)
    pdf.set_text_color(*COR_TEXTO)
    pdf.multi_cell(pdf.epw - recuo, altura, limpo, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _render_rotulo_valor(
    pdf: FPDF,
    rotulo: str,
    valor: str,
    altura: float = 4.15,
    tamanho: float = 8.55,
) -> None:
    """Renderiza 'Rótulo em negrito: valor em texto normal' com quebra automática alinhada."""
    val_limpo = _limpar(valor.strip())
    if not val_limpo:
        return
    rot_limpo = _limpar(f"{rotulo}: ")
    # Escapa asteriscos para uso seguro com markdown=True do fpdf2
    rot_md = rot_limpo.replace("*", "")
    val_md = val_limpo.replace("*", "")
    pdf.set_font("Helvetica", "", tamanho)
    pdf.set_text_color(*COR_TEXTO)
    pdf.multi_cell(
        pdf.epw,
        altura,
        f"**{rot_md}**{val_md}",
        markdown=True,
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )


def gerar_curriculo_pdf_bytes(
    vaga: dict,
    perfil: PerfilCandidato | None = None,
    limite_projetos: int = 3,
    idioma: str = "PT",
) -> bytes:
    perfil_atual = perfil if perfil is not None else carregar_perfil()
    rot = ROTULOS["EN" if idioma.upper() == "EN" else "PT"]

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(left=14, top=12, right=14)
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    # ==========================================================
    # CABEÇALHO EXECUTIVO CENTRALIZADO COM LINKS CLICÁVEIS
    # ==========================================================
    pdf.set_font("Helvetica", "B", 17)
    pdf.set_text_color(*COR_PRIMARIA)
    pdf.cell(0, 7.2, _limpar(perfil_atual.nome.upper()), align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    objetivo = vaga.get("titulo_vaga") or perfil_atual.objetivo_padrao or "IT Intern"
    pdf.set_font("Helvetica", "B", 9.6)
    pdf.set_text_color(*COR_MUTED)
    pdf.multi_cell(
        pdf.epw,
        4.6,
        _limpar(objetivo),
        align="C",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    # Linha de contato e links centralizada
    partes_contato = [
        p.strip()
        for p in [perfil_atual.cidade_uf, perfil_atual.telefone, perfil_atual.email]
        if p and p.strip()
    ]
    if partes_contato:
        pdf.set_font("Helvetica", "", 8.6)
        pdf.set_text_color(*COR_TEXTO)
        pdf.cell(
            0,
            4.3,
            _limpar("  \xb7  ".join(partes_contato)),
            align="C",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    links_itens: list[tuple[str, str]] = []
    if perfil_atual.github.strip():
        links_itens.append((f"GitHub: {perfil_atual.github.strip()}", _normalizar_url(perfil_atual.github)))
    if perfil_atual.linkedin.strip():
        links_itens.append((f"LinkedIn: {perfil_atual.linkedin.strip()}", _normalizar_url(perfil_atual.linkedin)))

    if links_itens:
        pdf.set_font("Helvetica", "", 8.5)
        sep = "   |   "
        largura_total = sum(pdf.get_string_width(_limpar(lbl)) for lbl, _ in links_itens) + pdf.get_string_width(sep) * (len(links_itens) - 1)
        x_start = pdf.l_margin + max(0.0, (pdf.epw - largura_total) / 2.0)
        pdf.set_x(x_start)
        for idx, (lbl, url) in enumerate(links_itens):
            if idx > 0:
                pdf.set_text_color(*COR_MUTED)
                pdf.cell(pdf.get_string_width(sep), 4.2, sep)
            pdf.set_text_color(*COR_PRIMARIA)
            lbl_clean = _limpar(lbl)
            pdf.cell(pdf.get_string_width(lbl_clean), 4.2, lbl_clean, link=url)
        pdf.ln(5.2)
    else:
        pdf.ln(1.5)

    # Linha de acento abaixo do cabeçalho
    y_hdr = pdf.get_y()
    pdf.set_draw_color(*COR_PRIMARIA)
    pdf.set_line_width(0.55)
    pdf.line(pdf.l_margin, y_hdr, pdf.w - pdf.r_margin, y_hdr)
    pdf.set_line_width(0.25)
    pdf.ln(2.6)

    def secao(titulo: str) -> None:
        pdf.ln(2.2)
        pdf.set_font("Helvetica", "B", 9.6)
        pdf.set_text_color(*COR_PRIMARIA)
        pdf.cell(0, 4.8, _limpar(titulo.upper()), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y_line = pdf.get_y() + 0.3
        pdf.set_draw_color(*COR_LINHA)
        pdf.set_line_width(0.35)
        pdf.line(pdf.l_margin, y_line, pdf.w - pdf.r_margin, y_line)
        pdf.ln(2.0)
        pdf.set_text_color(*COR_TEXTO)

    # ==========================================================
    # RESUMO PROFISSIONAL
    # ==========================================================
    resumo = (vaga.get("resumo_adaptado") or perfil_atual.resumo_padrao or "").strip()
    if resumo:
        pdf.set_font("Helvetica", "B", 9.6)
        pdf.set_text_color(*COR_PRIMARIA)
        pdf.cell(0, 4.8, _limpar(rot["sec_objetivo"].upper()), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y_line = pdf.get_y() + 0.3
        pdf.set_draw_color(*COR_LINHA)
        pdf.set_line_width(0.35)
        pdf.line(pdf.l_margin, y_line, pdf.w - pdf.r_margin, y_line)
        pdf.ln(2.0)
        pdf.set_font("Helvetica", "", 8.85)
        pdf.set_text_color(*COR_TEXTO)
        pdf.multi_cell(pdf.epw, 4.35, _limpar(resumo), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # ==========================================================
    # EXPERIÊNCIA PROFISSIONAL
    # ==========================================================
    if perfil_atual.experiencias:
        secao(rot["sec_exp"])
        for idx, exp in enumerate(perfil_atual.experiencias):
            _render_linha_duas_colunas(
                pdf,
                esquerda=exp.empresa,
                direita=exp.local,
                fonte_esq=("Helvetica", "B", 9.2),
                cor_esq=COR_TEXTO,
                fonte_dir=("Helvetica", "", 8.4),
                cor_dir=COR_MUTED,
                altura=4.4,
            )
            _render_linha_duas_colunas(
                pdf,
                esquerda=exp.cargo,
                direita=exp.periodo,
                fonte_esq=("Helvetica", "I", 8.7),
                cor_esq=COR_PRIMARIA,
                fonte_dir=("Helvetica", "I", 8.3),
                cor_dir=COR_MUTED,
                altura=4.1,
            )
            pdf.ln(0.6)
            for at in exp.atividades:
                _render_bullet(pdf, at, altura=4.05)
            if idx < len(perfil_atual.experiencias) - 1:
                pdf.ln(2.0)

    # ==========================================================
    # FORMAÇÃO ACADÊMICA
    # ==========================================================
    if perfil_atual.formacoes:
        secao(rot["sec_form"])
        for idx, form in enumerate(perfil_atual.formacoes):
            _render_linha_duas_colunas(
                pdf,
                esquerda=form.instituicao,
                direita=form.local,
                fonte_esq=("Helvetica", "B", 9.1),
                cor_esq=COR_TEXTO,
                fonte_dir=("Helvetica", "", 8.4),
                cor_dir=COR_MUTED,
                altura=4.4,
            )
            detalhe_form = " | ".join(p for p in [form.curso, form.detalhes] if p.strip())
            if detalhe_form:
                pdf.set_font("Helvetica", "", 8.65)
                pdf.set_text_color(*COR_TEXTO)
                pdf.multi_cell(pdf.epw, 4.15, _limpar(detalhe_form), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            if idx < len(perfil_atual.formacoes) - 1:
                pdf.ln(1.5)

    # ==========================================================
    # PROJETOS RELEVANTES EM TECNOLOGIA (HIERARQUIA LIMPA)
    # ==========================================================
    projetos_ordenados = _ordenar_projetos(perfil_atual.projetos, vaga.get("projetos_prioritarios", ""))
    if projetos_ordenados:
        secao(rot["sec_proj"])
        for idx, proj in enumerate(projetos_ordenados[:limite_projetos]):
            pdf.set_font("Helvetica", "B", 9.1)
            pdf.set_text_color(*COR_TEXTO)
            pdf.multi_cell(pdf.epw, 4.3, _limpar(proj.titulo), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            if proj.stack.strip():
                pdf.set_font("Helvetica", "I", 8.2)
                pdf.set_text_color(*COR_MUTED)
                pdf.multi_cell(
                    pdf.epw,
                    3.85,
                    _limpar(f"{rot['lbl_stack']}: {proj.stack.strip()}"),
                    new_x=XPos.LMARGIN,
                    new_y=YPos.NEXT,
                )

            if proj.descricao.strip():
                pdf.set_font("Helvetica", "", 8.6)
                pdf.set_text_color(*COR_TEXTO)
                pdf.multi_cell(pdf.epw, 4.05, _limpar(proj.descricao.strip()), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            if idx < min(len(projetos_ordenados), limite_projetos) - 1:
                pdf.ln(1.9)

    # ==========================================================
    # COMPETÊNCIAS TÉCNICAS E CERTIFICAÇÕES
    # ==========================================================
    secao(rot["sec_comp"])

    ats = (vaga.get("palavras_chave_ats") or "").strip()
    if ats:
        ats_formatado = ats.replace(" | ", "  \xb7  ")
        ats_texto = _limpar(f"{rot['lbl_ats']}: {ats_formatado}")
        pdf.set_fill_color(*COR_CAIXA_BG)
        pdf.set_draw_color(*COR_LINHA)
        pdf.set_font("Helvetica", "B", 8.55)
        pdf.set_text_color(*COR_PRIMARIA)
        pdf.multi_cell(
            pdf.epw,
            4.8,
            f"  {ats_texto}",
            border=0,
            fill=True,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.ln(1.4)

    comp = perfil_atual.competencias
    pares_comp = [
        (rot["lbl_ling"], comp.linguagens_frameworks),
        (rot["lbl_infra"], comp.bancos_cloud_infra),
        (rot["lbl_seg"], comp.seguranca),
        (rot["lbl_cursos"], comp.cursos),
        (rot["lbl_idiomas"], comp.idiomas),
        (rot["lbl_adic"], comp.adicionais),
    ]
    for lbl, val in pares_comp:
        if val and val.strip():
            _render_rotulo_valor(pdf, lbl, val, altura=4.05, tamanho=8.5)
            pdf.ln(0.45)

    return bytes(pdf.output())


def gerar_preview_html_curriculo(
    vaga: dict,
    perfil: PerfilCandidato | None = None,
    limite_projetos: int = 3,
    idioma: str = "PT",
) -> str:
    """Gera uma prévia HTML fiel ao novo layout executivo A4 do PDF."""
    perfil_atual = perfil if perfil is not None else carregar_perfil()
    rot = ROTULOS["EN" if idioma.upper() == "EN" else "PT"]
    esc = html.escape

    contato = " · ".join(
        esc(p.strip())
        for p in [perfil_atual.cidade_uf, perfil_atual.telefone, perfil_atual.email]
        if p and p.strip()
    )
    links = []
    if perfil_atual.github.strip():
        links.append(
            f"<a href='{esc(_normalizar_url(perfil_atual.github))}' target='_blank' rel='noopener noreferrer'>"
            f"GitHub: {esc(perfil_atual.github.strip())}</a>"
        )
    if perfil_atual.linkedin.strip():
        links.append(
            f"<a href='{esc(_normalizar_url(perfil_atual.linkedin))}' target='_blank' rel='noopener noreferrer'>"
            f"LinkedIn: {esc(perfil_atual.linkedin.strip())}</a>"
        )
    links_html = " &nbsp;|&nbsp; ".join(links)

    objetivo = esc(vaga.get("titulo_vaga") or perfil_atual.objetivo_padrao)
    resumo = esc(vaga.get("resumo_adaptado") or perfil_atual.resumo_padrao)

    exp_blocks = []
    for exp in perfil_atual.experiencias:
        bullets = "".join(
            f"<li>{esc(a.strip().lstrip('- ').lstrip('• '))}</li>"
            for a in exp.atividades
            if a.strip()
        )
        exp_blocks.append(
            f"<div class='item'>"
            f"  <div class='row'><strong>{esc(exp.empresa)}</strong><span class='muted'>{esc(exp.local)}</span></div>"
            f"  <div class='row'><span class='role'>{esc(exp.cargo)}</span><span class='muted italic'>{esc(exp.periodo)}</span></div>"
            f"  <ul>{bullets}</ul>"
            f"</div>"
        )

    form_blocks = []
    for form in perfil_atual.formacoes:
        det = " | ".join(esc(p) for p in [form.curso, form.detalhes] if p.strip())
        form_blocks.append(
            f"<div class='item'>"
            f"  <div class='row'><strong>{esc(form.instituicao)}</strong><span class='muted'>{esc(form.local)}</span></div>"
            f"  <div>{det}</div>"
            f"</div>"
        )

    proj_ord = _ordenar_projetos(perfil_atual.projetos, vaga.get("projetos_prioritarios", ""))[:limite_projetos]
    proj_blocks = []
    for proj in proj_ord:
        stack_html = (
            f"<div class='stack'>{esc(rot['lbl_stack'])}: {esc(proj.stack.strip())}</div>"
            if proj.stack.strip()
            else ""
        )
        proj_blocks.append(
            f"<div class='item'>"
            f"  <strong>{esc(proj.titulo)}</strong>"
            f"  {stack_html}"
            f"  <div>{esc(proj.descricao)}</div>"
            f"</div>"
        )

    ats = (vaga.get("palavras_chave_ats") or "").strip()
    ats_html = (
        f"<div class='ats-box'><strong>{esc(rot['lbl_ats'])}:</strong> {esc(ats.replace(' | ', ' · '))}</div>"
        if ats
        else ""
    )

    comp = perfil_atual.competencias
    comp_items = [
        (rot["lbl_ling"], comp.linguagens_frameworks),
        (rot["lbl_infra"], comp.bancos_cloud_infra),
        (rot["lbl_seg"], comp.seguranca),
        (rot["lbl_cursos"], comp.cursos),
        (rot["lbl_idiomas"], comp.idiomas),
        (rot["lbl_adic"], comp.adicionais),
    ]
    comp_html = "".join(
        f"<p><strong>{esc(lbl)}:</strong> {esc(val.strip())}</p>"
        for lbl, val in comp_items
        if val and val.strip()
    )

    return f"""
    <div style="
        background:#ffffff; color:#20242a; font-family:Helvetica,Arial,sans-serif;
        padding:30px 36px; border:1px solid #d4dae3; border-radius:8px;
        max-width:790px; margin:0 auto; font-size:12.4px; line-height:1.45;
        box-shadow:0 4px 16px rgba(0,0,0,0.08);
    ">
      <style>
        .cv-header {{ text-align:center; border-bottom:2px solid #16325c; padding-bottom:10px; margin-bottom:12px; }}
        .cv-h1 {{ color:#16325c; font-size:21px; font-weight:700; letter-spacing:0.4px; margin:0 0 3px 0; }}
        .cv-obj {{ color:#5f6876; font-size:13px; font-weight:700; margin:0 0 5px 0; }}
        .cv-meta {{ color:#20242a; font-size:11.6px; margin:2px 0; }}
        .cv-links a {{ color:#16325c; text-decoration:none; font-weight:500; }}
        .cv-sec {{ color:#16325c; font-size:12.2px; font-weight:700; text-transform:uppercase;
                   letter-spacing:0.5px; border-bottom:1px solid #c3cede; padding-bottom:3px; margin:15px 0 8px 0; }}
        .item {{ margin-bottom:10px; }}
        .row {{ display:flex; justify-content:space-between; align-items:baseline; gap:12px; }}
        .role {{ color:#16325c; font-style:italic; font-size:12px; }}
        .muted {{ color:#5f6876; font-size:11.5px; white-space:nowrap; }}
        .italic {{ font-style:italic; }}
        .stack {{ color:#5f6876; font-style:italic; font-size:11.4px; margin:1px 0 3px 0; }}
        .ats-box {{ background:#f2f6fc; color:#16325c; padding:7px 10px; border-radius:4px;
                    font-size:11.8px; margin-bottom:8px; }}
        ul {{ margin:4px 0 0 18px; padding:0; }}
        li {{ margin-bottom:2.5px; }}
        p {{ margin:3.5px 0; }}
      </style>
      <div class="cv-header">
        <div class="cv-h1">{esc(perfil_atual.nome.upper())}</div>
        <div class="cv-obj">{objetivo}</div>
        <div class="cv-meta">{contato}</div>
        <div class="cv-meta cv-links">{links_html}</div>
      </div>

      <div class="cv-sec">{esc(rot['sec_objetivo'])}</div>
      <p>{resumo}</p>

      <div class="cv-sec">{esc(rot['sec_exp'])}</div>
      {''.join(exp_blocks)}

      <div class="cv-sec">{esc(rot['sec_form'])}</div>
      {''.join(form_blocks)}

      <div class="cv-sec">{esc(rot['sec_proj'])}</div>
      {''.join(proj_blocks)}

      <div class="cv-sec">{esc(rot['sec_comp'])}</div>
      {ats_html}
      {comp_html}
    </div>
    """
