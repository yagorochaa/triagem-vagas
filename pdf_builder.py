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
        "sec_objetivo": "Objetivo e Resumo Profissional",
        "lbl_objetivo": "Objetivo",
        "sec_exp": "Experiência Profissional",
        "sec_form": "Formação Acadêmica",
        "sec_proj": "Projetos Relevantes em Tecnologia",
        "sec_comp": "Competências Técnicas e Certificações",
        "lbl_ats": "Destaques para a vaga",
        "lbl_ling": "Linguagens e Frameworks",
        "lbl_infra": "Bancos, Cloud e Infraestrutura",
        "lbl_seg": "Segurança",
        "lbl_cursos": "Cursos",
        "lbl_idiomas": "Idiomas",
        "lbl_adic": "Adicionais",
    },
    "EN": {
        "sec_objetivo": "Objective & Professional Summary",
        "lbl_objetivo": "Target Role",
        "sec_exp": "Professional Experience",
        "sec_form": "Education",
        "sec_proj": "Relevant Technical Projects",
        "sec_comp": "Technical Skills & Certifications",
        "lbl_ats": "Key Role Highlights",
        "lbl_ling": "Languages & Frameworks",
        "lbl_infra": "Databases, Cloud & Infrastructure",
        "lbl_seg": "Security",
        "lbl_cursos": "Courses & Certifications",
        "lbl_idiomas": "Languages",
        "lbl_adic": "Additional Information",
    },
}


def _limpar(texto: str) -> str:
    # Garante compatibilidade total com fontes padrão PDF (Latin-1) sem quebrar caracteres
    substituicoes = {
        "—": "-",
        "–": "-",
        "•": "-",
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


def gerar_curriculo_pdf_bytes(
    vaga: dict,
    perfil: PerfilCandidato | None = None,
    limite_projetos: int = 3,
    idioma: str = "PT",
) -> bytes:
    perfil_atual = perfil if perfil is not None else carregar_perfil()
    rot = ROTULOS["EN" if idioma.upper() == "EN" else "PT"]

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    # Cabeçalho
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(20, 40, 75)
    pdf.cell(0, 8, _limpar(perfil_atual.nome.upper()), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(60, 60, 60)
    contato = " | ".join(
        parte for parte in [perfil_atual.cidade_uf, perfil_atual.telefone, perfil_atual.email] if parte.strip()
    )
    if contato:
        pdf.cell(0, 5, _limpar(contato), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    links = []
    if perfil_atual.github.strip():
        links.append(f"GitHub: {perfil_atual.github.strip()}")
    if perfil_atual.linkedin.strip():
        links.append(f"LinkedIn: {perfil_atual.linkedin.strip()}")
    if links:
        pdf.cell(0, 5, _limpar(" | ".join(links)), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    def secao(titulo: str) -> None:
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(20, 40, 75)
        pdf.cell(0, 6, _limpar(titulo.upper()), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y = pdf.get_y()
        pdf.set_draw_color(20, 40, 75)
        pdf.line(10, y, 200, y)
        pdf.ln(2)
        pdf.set_text_color(30, 30, 30)

    # Objetivo & Resumo Adaptado
    secao(rot["sec_objetivo"])
    objetivo = vaga.get("titulo_vaga") or perfil_atual.objetivo_padrao or "IT Intern"
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.multi_cell(
        pdf.epw,
        5,
        _limpar(f"{rot['lbl_objetivo']}: {objetivo}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    resumo = vaga.get("resumo_adaptado") or perfil_atual.resumo_padrao
    if resumo:
        pdf.set_font("Helvetica", "", 9.2)
        pdf.multi_cell(pdf.epw, 4.6, _limpar(resumo), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    # Experiência Profissional
    if perfil_atual.experiencias:
        secao(rot["sec_exp"])
        for idx, exp in enumerate(perfil_atual.experiencias):
            cabecalho_exp = f"{exp.empresa} — {exp.local}" if exp.local.strip() else exp.empresa
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.multi_cell(pdf.epw, 5, _limpar(cabecalho_exp), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            sub_exp = " | ".join(p for p in [exp.cargo, exp.periodo] if p.strip())
            if sub_exp:
                pdf.set_font("Helvetica", "I", 9)
                pdf.multi_cell(pdf.epw, 4.5, _limpar(sub_exp), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            pdf.set_font("Helvetica", "", 9)
            for at in exp.atividades:
                if at.strip():
                    texto_at = at.strip()
                    if not texto_at.startswith("-"):
                        texto_at = f"- {texto_at}"
                    pdf.multi_cell(pdf.epw, 4.4, _limpar(texto_at), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            pdf.ln(1.5 if idx < len(perfil_atual.experiencias) - 1 else 2)

    # Formação Acadêmica
    if perfil_atual.formacoes:
        secao(rot["sec_form"])
        for form in perfil_atual.formacoes:
            cabecalho_form = f"{form.instituicao} — {form.local}" if form.local.strip() else form.instituicao
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.multi_cell(pdf.epw, 5, _limpar(cabecalho_form), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            detalhe_form = " | ".join(p for p in [form.curso, form.detalhes] if p.strip())
            if detalhe_form:
                pdf.set_font("Helvetica", "", 9)
                pdf.multi_cell(pdf.epw, 4.5, _limpar(detalhe_form), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1.5)
        pdf.ln(0.5)

    # Projetos Priorizados pela IA
    projetos_ordenados = _ordenar_projetos(perfil_atual.projetos, vaga.get("projetos_prioritarios", ""))
    if projetos_ordenados:
        secao(rot["sec_proj"])
        for proj in projetos_ordenados[:limite_projetos]:
            titulo_proj = f"{proj.titulo} ({proj.stack})" if proj.stack.strip() else proj.titulo
            pdf.set_font("Helvetica", "B", 9.3)
            pdf.multi_cell(pdf.epw, 4.6, _limpar(titulo_proj), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            if proj.descricao.strip():
                pdf.set_font("Helvetica", "", 8.9)
                pdf.multi_cell(pdf.epw, 4.3, _limpar(proj.descricao), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1)

    # Competências Técnicas + Destaque ATS
    secao(rot["sec_comp"])
    ats = (vaga.get("palavras_chave_ats") or "").strip()
    if ats:
        pdf.set_font("Helvetica", "B", 9)
        pdf.multi_cell(
            pdf.epw,
            4.5,
            _limpar(f"{rot['lbl_ats']}: {ats.replace(' | ', ', ')}"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    comp = perfil_atual.competencias
    linhas_comp = []
    if comp.linguagens_frameworks.strip():
        linhas_comp.append(f"{rot['lbl_ling']}: {comp.linguagens_frameworks.strip()}")
    if comp.bancos_cloud_infra.strip():
        linhas_comp.append(f"{rot['lbl_infra']}: {comp.bancos_cloud_infra.strip()}")
    if comp.seguranca.strip():
        linhas_comp.append(f"{rot['lbl_seg']}: {comp.seguranca.strip()}")
    if comp.cursos.strip():
        linhas_comp.append(f"{rot['lbl_cursos']}: {comp.cursos.strip()}")
    if comp.idiomas.strip():
        linhas_comp.append(f"{rot['lbl_idiomas']}: {comp.idiomas.strip()}")
    if comp.adicionais.strip():
        linhas_comp.append(f"{rot['lbl_adic']}: {comp.adicionais.strip()}")

    if linhas_comp:
        pdf.set_font("Helvetica", "", 8.9)
        pdf.multi_cell(
            pdf.epw,
            4.4,
            _limpar("\n".join(linhas_comp)),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    return bytes(pdf.output())


def gerar_preview_html_curriculo(
    vaga: dict,
    perfil: PerfilCandidato | None = None,
    limite_projetos: int = 3,
    idioma: str = "PT",
) -> str:
    """Gera uma prévia HTML fiel ao layout A4 do PDF para visualização instantânea no Streamlit."""
    perfil_atual = perfil if perfil is not None else carregar_perfil()
    rot = ROTULOS["EN" if idioma.upper() == "EN" else "PT"]
    esc = html.escape

    contato = " | ".join(
        esc(p) for p in [perfil_atual.cidade_uf, perfil_atual.telefone, perfil_atual.email] if p.strip()
    )
    links = []
    if perfil_atual.github.strip():
        links.append(f"GitHub: {esc(perfil_atual.github.strip())}")
    if perfil_atual.linkedin.strip():
        links.append(f"LinkedIn: {esc(perfil_atual.linkedin.strip())}")
    links_html = " | ".join(links)

    objetivo = esc(vaga.get("titulo_vaga") or perfil_atual.objetivo_padrao)
    resumo = esc(vaga.get("resumo_adaptado") or perfil_atual.resumo_padrao)

    exp_blocks = []
    for exp in perfil_atual.experiencias:
        cab = f"{esc(exp.empresa)} — {esc(exp.local)}" if exp.local.strip() else esc(exp.empresa)
        sub = " | ".join(esc(p) for p in [exp.cargo, exp.periodo] if p.strip())
        bullets = "".join(f"<li>{esc(a.strip().lstrip('- '))}</li>" for a in exp.atividades if a.strip())
        exp_blocks.append(
            f"<div class='item'><strong>{cab}</strong>"
            f"<div class='sub'>{sub}</div>"
            f"<ul>{bullets}</ul></div>"
        )

    form_blocks = []
    for form in perfil_atual.formacoes:
        cab = f"{esc(form.instituicao)} — {esc(form.local)}" if form.local.strip() else esc(form.instituicao)
        det = " | ".join(esc(p) for p in [form.curso, form.detalhes] if p.strip())
        form_blocks.append(f"<div class='item'><strong>{cab}</strong><div>{det}</div></div>")

    proj_ord = _ordenar_projetos(perfil_atual.projetos, vaga.get("projetos_prioritarios", ""))[:limite_projetos]
    proj_blocks = []
    for proj in proj_ord:
        tit = f"{esc(proj.titulo)} ({esc(proj.stack)})" if proj.stack.strip() else esc(proj.titulo)
        proj_blocks.append(f"<div class='item'><strong>{tit}</strong><div>{esc(proj.descricao)}</div></div>")

    ats = (vaga.get("palavras_chave_ats") or "").strip()
    ats_html = (
        f"<p><strong>{esc(rot['lbl_ats'])}:</strong> {esc(ats.replace(' | ', ', '))}</p>" if ats else ""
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
        background:#ffffff; color:#1e1e1e; font-family:Helvetica,Arial,sans-serif;
        padding:26px 30px; border:1px solid #d4dae3; border-radius:8px;
        max-width:780px; margin:0 auto; font-size:12.5px; line-height:1.42;
        box-shadow:0 2px 10px rgba(0,0,0,0.06);
    ">
      <style>
        .cv-h1 {{ color:#14284b; font-size:20px; font-weight:700; margin:0 0 4px 0; }}
        .cv-meta {{ color:#444; font-size:11.5px; margin:0 0 2px 0; }}
        .cv-sec {{ color:#14284b; font-size:12.5px; font-weight:700; text-transform:uppercase;
                   border-bottom:1.5px solid #14284b; padding-bottom:2px; margin:14px 0 6px 0; }}
        .item {{ margin-bottom:8px; }}
        .sub {{ font-style:italic; color:#333; margin-bottom:2px; }}
        ul {{ margin:3px 0 0 18px; padding:0; }}
        li {{ margin-bottom:2px; }}
        p {{ margin:3px 0; }}
      </style>
      <div class="cv-h1">{esc(perfil_atual.nome.upper())}</div>
      <div class="cv-meta">{contato}</div>
      <div class="cv-meta">{links_html}</div>

      <div class="cv-sec">{esc(rot['sec_objetivo'])}</div>
      <p><strong>{esc(rot['lbl_objetivo'])}:</strong> {objetivo}</p>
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
