import json
import os
import re
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from profile_manager import PerfilCandidato, carregar_perfil, nome_curto, perfil_para_texto

load_dotenv()

MODELOS_FALLBACK_PADRAO = (
    "gemini-3.5-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
)


class AnaliseProfissionalVaga(BaseModel):
    titulo_vaga: str = Field(description="Titulo exato ou resumido do cargo.")
    empresa: str = Field(description="Nome da empresa anunciante ou 'Nao informado'.")
    trilha: str = Field(
        description="Classifique em uma opcao: 'Desenvolvimento', 'Suporte e Infra', 'Ciberseguranca' ou 'TI Geral'."
    )
    local_e_modelo: str = Field(description="Cidade/UF e modalidade (Presencial, Hibrido ou Remoto).")
    compativel_horario_local: bool = Field(
        description="True se horario e localidade/modalidade sao compativeis com a disponibilidade do candidato."
    )
    score_aderencia: int = Field(ge=0, le=100, description="Nota realista de 0 a 100.")
    bolsa_ou_salario: str = Field(
        default="Nao informado",
        description="Valor da bolsa-auxilio ou faixa salarial mencionada na vaga, ou 'Nao informado'.",
    )
    carga_horaria: str = Field(
        default="Nao informado",
        description="Carga horaria semanal/diaria ou turno (ex: '30h/semana - Manha/Tarde'), ou 'Nao informado'.",
    )
    beneficios: list[str] = Field(
        default_factory=list,
        description="Beneficios citados na vaga (ex: VT, VR, seguro de vida, gympass, home office).",
    )
    red_flags: list[str] = Field(
        default_factory=list,
        description="Sinais de alerta reais encontrados na vaga (ex: estagio exigindo 2+ anos de experiencia, escopo de pleno/senior, PJ disfarcado, turno abusivo). Lista vazia se nao houver.",
    )
    resumo_adaptado: str = Field(
        description="Resumo profissional de 3 linhas sob medida para o curriculo do candidato focado nesta vaga."
    )
    palavras_chave_ats: list[str] = Field(
        description="Top 6 a 8 palavras-chave tecnicas da vaga que o candidato ja domina."
    )
    projetos_prioritarios: list[str] = Field(
        description="Ordene ate 3 projetos mais relevantes do candidato para esta vaga usando exatamente os IDs/nomes dos projetos listados no perfil."
    )
    pontos_fortes: list[str] = Field(
        description="Experiencias, projetos ou cursos do candidato que dao match direto com a vaga."
    )
    pontos_atencao: list[str] = Field(
        description="Requisitos ausentes, nivel de idiomas ou alertas de turno/local."
    )
    mensagem_candidatura: str = Field(
        description="Mensagem persuasiva e direta (3 a 4 linhas) para enviar ao recrutador."
    )


class AvaliacaoRespostaEntrevista(BaseModel):
    nota: int = Field(ge=0, le=10, description="Nota de 0 a 10 para a resposta do candidato.")
    pontos_positivos: list[str] = Field(description="O que o candidato mandou bem na resposta.")
    pontos_melhoria: list[str] = Field(description="O que faltou ou pode ser melhor estruturado.")
    resposta_modelo: str = Field(
        description="Exemplo conciso (3 a 5 linhas) de como responder ainda melhor usando fatos reais do curriculo."
    )
    proxima_pergunta: str = Field(
        description="Proxima pergunta tecnica ou comportamental do entrevistador para continuar a simulacao."
    )


class ExperienciaEN(BaseModel):
    empresa: str
    local: str
    cargo: str
    periodo: str
    atividades: list[str]


class FormacaoEN(BaseModel):
    instituicao: str
    local: str
    curso: str
    detalhes: str


class ProjetoEN(BaseModel):
    id: str
    titulo: str
    stack: str
    descricao: str


class CurriculoTraduzidoEN(BaseModel):
    objetivo: str
    resumo_adaptado: str
    palavras_chave_ats: str
    experiencias: list[ExperienciaEN]
    formacoes: list[FormacaoEN]
    projetos: list[ProjetoEN]
    linguagens_frameworks: str
    bancos_cloud_infra: str
    seguranca: str = ""
    cursos: str
    idiomas: str = ""
    adicionais: str


def _get_client_e_modelo() -> tuple[genai.Client, str]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "cole_sua_chave_aqui":
        raise RuntimeError("Configure sua GEMINI_API_KEY no arquivo .env.")
    modelo = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    timeout_ms = int(os.getenv("GEMINI_TIMEOUT_MS", "35000"))
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    ), modelo


def _lista_modelos_com_fallback(modelo_principal: str) -> list[str]:
    extras_env = os.getenv("GEMINI_FALLBACK_MODELS", "").strip()
    extras = (
        [m.strip() for m in extras_env.split(",") if m.strip()]
        if extras_env
        else list(MODELOS_FALLBACK_PADRAO)
    )
    ordem: list[str] = []
    for m in [modelo_principal, *extras]:
        if m and m not in ordem:
            ordem.append(m)
    return ordem


def _erro_transitorio(err: Exception) -> bool:
    txt = str(err).lower()
    sinais = (
        "503",
        "429",
        "unavailable",
        "resource_exhausted",
        "overloaded",
        "alta demanda",
        "high demand",
        "rate limit",
        "deadline exceeded",
        "timeout",
        "timed out",
        "504",
        "not_found",
        "404",
    )
    return any(s in txt for s in sinais)


def _gerar_com_fallback(contents: str, config: types.GenerateContentConfig):
    client, modelo_principal = _get_client_e_modelo()
    modelos = _lista_modelos_com_fallback(modelo_principal)
    ultimo_erro: Exception | None = None

    for idx_modelo, modelo in enumerate(modelos):
        for tentativa in range(2):
            try:
                return client.models.generate_content(
                    model=modelo,
                    contents=contents,
                    config=config,
                )
            except Exception as err:
                ultimo_erro = err
                if not _erro_transitorio(err):
                    raise
                err_low = str(err).lower()
                pular_modelo = "404" in err_low or "timeout" in err_low or "timed out" in err_low
                if tentativa == 0 and idx_modelo == 0 and not pular_modelo:
                    time.sleep(1.5)
                else:
                    break

    raise RuntimeError(
        f"Todos os modelos Gemini estão temporariamente indisponíveis ({', '.join(modelos)}). "
        f"Último erro: {ultimo_erro}"
    ) from ultimo_erro


def _obter_perfil(perfil: PerfilCandidato | None) -> PerfilCandidato:
    return perfil if perfil is not None else carregar_perfil()


def extrair_link(texto: str, link_manual: str = "") -> str:
    if link_manual and link_manual.strip():
        return link_manual.strip()
    match = re.search(r"https?://[^\s\)\]>]+", texto)
    return match.group(0) if match else "Nao informado"


def analisar_com_ia(texto_vaga: str, perfil: PerfilCandidato | None = None) -> AnaliseProfissionalVaga:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)
    regras = perfil_atual.regras_triagem
    ids_projetos = ", ".join(p.id for p in perfil_atual.projetos if p.id) or "Nenhum projeto cadastrado"
    trilhas_txt = ", ".join(regras.trilhas_alvo) if regras.trilhas_alvo else "Desenvolvimento, Suporte e Infra, Ciberseguranca, TI Geral"
    regra_remoto = "ou Remoto" if regras.aceita_remoto else "(apenas presencial/hibrido na cidade base)"

    prompt = f"""
Voce e um Tech Recruiter Senior e Especialista em Otimizacao de Curriculos (ATS).
Analise a VAGA abaixo comparando com o CURRICULO do candidato {perfil_atual.nome}.

Contexto e restricoes de triagem:
- Localidade base: {regras.cidade_uf} {regra_remoto}.
- Turnos disponiveis: {regras.turnos_disponiveis}.
- Restricao de horario: {regras.restricao_turno}.
- Trilhas alvo: {trilhas_txt}.
- IDs validos para `projetos_prioritarios` (escolha ate 3 em ordem de relevancia): {ids_projetos}.

Regras:
1. Se a vaga conflitar com a restricao de horario ou exigir presencial fora da regiao de {regras.cidade_uf} sem atender a preferencia de remoto, defina `compativel_horario_local` como false e penalize o score.
2. Nunca invente experiencias, cursos ou tecnologias que nao estejam no curriculo.
3. Em `projetos_prioritarios`, utilize exatamente os IDs listados acima.
4. Extraia bolsa/salario, beneficios e carga horaria se citados (caso contrario use 'Nao informado' ou lista vazia).
5. Em `red_flags`, sinalize alertas genuinos (ex: estagio exigindo 2+ anos de experiencia, escopo de pleno/senior, PJ disfarcado, horario incompatível com lei do estagio >30h/sem). Se a vaga for saudavel, retorne lista vazia.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=AnaliseProfissionalVaga,
            temperature=0.2,
        ),
    )
    return AnaliseProfissionalVaga.model_validate_json(resposta.text)


def responder_pergunta_formulario(
    texto_vaga: str,
    pergunta: str,
    perfil: PerfilCandidato | None = None,
) -> str:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)
    candidato = nome_curto(perfil_atual.nome)

    prompt = f"""
Voce esta ajudando {candidato} a preencher um formulario de candidatura (Gupy, LinkedIn, Workday ou e-mail).
Escreva uma resposta em primeira pessoa, natural, objetiva (1 a 2 paragrafos curtos), autentica e tecnicamente convincente usando APENAS fatos reais do curriculo, experiencias e projetos abaixo.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}

=== PERGUNTA DO FORMULARIO ===
{pergunta}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.35),
    )
    return resposta.text.strip()


def gerar_roteiro_entrevista(texto_vaga: str, perfil: PerfilCandidato | None = None) -> str:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)
    candidato = nome_curto(perfil_atual.nome)

    prompt = f"""
Atue como entrevistador tecnico e mentor de carreira preparando {candidato} para uma entrevista desta vaga.
Gere em Markdown bem estruturado:
1. **5 Perguntas Tecnicas e Comportamentais Provaveis** (cruzando a vaga com experiencias e projetos reais do curriculo) + **Como responder bem** em 2 linhas cada.
2. **Como contornar possiveis pontos fracos** (ex: nivel de idioma ou alguma ferramenta que ainda nao usou em producao) mostrando dominio pratico e aprendizado rapido.
3. **2 Perguntas inteligentes para {candidato} fazer ao entrevistador** no final.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.3),
    )
    return resposta.text.strip()


def gerar_mensagem_followup(
    vaga: dict,
    dias_sem_resposta: int,
    perfil: PerfilCandidato | None = None,
) -> str:
    perfil_atual = _obter_perfil(perfil)
    candidato = nome_curto(perfil_atual.nome)
    contato = vaga.get("contato_recrutador") or "recrutador(a)"

    prompt = f"""
Escreva uma mensagem curta (3 a 4 linhas), educada, profissional e nao invasiva de follow-up em primeira pessoa para {candidato} enviar via LinkedIn ou e-mail.
Contexto:
- Destinatario: {contato}
- Vaga: {vaga.get('titulo_vaga')} na empresa {vaga.get('empresa')}
- Tempo desde a candidatura/ultimo contato: {dias_sem_resposta} dias
- Pontos fortes do candidato nesta vaga: {vaga.get('pontos_fortes', '')}
- Objetivo: demonstrar interesse genuino e perguntar gentilmente se ha alguma atualizacao sobre o processo seletivo.
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.35),
    )
    return resposta.text.strip()


def gerar_carta_apresentacao(
    texto_vaga: str,
    idioma: str = "PT",
    perfil: PerfilCandidato | None = None,
) -> str:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)
    lingua = "English (natural, concise, professional US/international tone)" if idioma.upper() == "EN" else "Português do Brasil (natural, direto e profissional)"

    prompt = f"""
Escreva uma Carta de Apresentacao (Cover Letter) de 3 paragrafos curtos em {lingua} para o candidato {perfil_atual.nome}.
Regras:
- Use APENAS experiencias, projetos e cursos reais do curriculo abaixo.
- Conecte 2 ou 3 requisitos principais da vaga com entregas concretas do candidato.
- Finalize com assinatura contendo nome, cidade, GitHub e LinkedIn.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.35),
    )
    return resposta.text.strip()


def gerar_email_candidatura(
    texto_vaga: str,
    idioma: str = "PT",
    perfil: PerfilCandidato | None = None,
) -> str:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)
    lingua = "English" if idioma.upper() == "EN" else "Português do Brasil"
    formato = "Subject: <linha de assunto>\n\n<corpo do e-mail>" if idioma.upper() == "EN" else "Assunto: <linha de assunto>\n\n<corpo do e-mail>"

    prompt = f"""
Escreva um e-mail completo e objetivo de candidatura com curriculo em anexo em {lingua} para {perfil_atual.nome}.
Use exatamente o formato:
{formato}

Regras:
- Corpo enxuto (2 paragrafos curtos + 3 bullet points de destaque ligados a vaga + assinatura com telefone, GitHub e LinkedIn).
- Use APENAS fatos reais do curriculo abaixo.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.35),
    )
    return resposta.text.strip()


def traduzir_curriculo_para_en(
    vaga: dict,
    perfil: PerfilCandidato | None = None,
) -> CurriculoTraduzidoEN:
    perfil_atual = _obter_perfil(perfil)
    # Traduz apenas os 3 projetos priorizados que realmente entram no PDF (3x mais rápido)
    nomes_prio = [p.strip().lower() for p in (vaga.get("projetos_prioritarios") or "").split("|") if p.strip()]
    projetos_sel = []
    usados: set[int] = set()
    for alvo in nomes_prio:
        for idx, proj in enumerate(perfil_atual.projetos):
            if idx in usados:
                continue
            if (proj.id and (proj.id.lower() in alvo or alvo in proj.id.lower())) or alvo in proj.titulo.lower():
                projetos_sel.append(proj)
                usados.add(idx)
                break
    for idx, proj in enumerate(perfil_atual.projetos):
        if len(projetos_sel) >= 3:
            break
        if idx not in usados:
            projetos_sel.append(proj)

    payload = {
        "objetivo": vaga.get("titulo_vaga") or perfil_atual.objetivo_padrao,
        "resumo_adaptado": vaga.get("resumo_adaptado") or perfil_atual.resumo_padrao,
        "palavras_chave_ats": vaga.get("palavras_chave_ats", ""),
        "experiencias": [e.model_dump() for e in perfil_atual.experiencias],
        "formacoes": [f.model_dump() for f in perfil_atual.formacoes],
        "projetos": [p.model_dump() for p in projetos_sel[:3]],
        "competencias": perfil_atual.competencias.model_dump(),
    }

    prompt = f"""
Translate the following Brazilian tech resume payload into natural, ATS-friendly, concise US English.
Rules:
- Keep proper nouns, company names, university names, project IDs, and technical stacks accurate (e.g. keep IDs like NorteClick, EcoScan, FlowCapital unchanged).
- Translate job titles, dates/months, bullet points, summary, courses, languages, and additional notes accurately without inventing facts.

=== RESUME PAYLOAD JSON ===
{json.dumps(payload, ensure_ascii=False)}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=CurriculoTraduzidoEN,
            temperature=0.15,
        ),
    )
    return CurriculoTraduzidoEN.model_validate_json(resposta.text)


def iniciar_entrevista_interativa(
    texto_vaga: str,
    perfil: PerfilCandidato | None = None,
) -> str:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)
    candidato = nome_curto(perfil_atual.nome)

    prompt = f"""
Voce e um entrevistador tecnico amigavel mas criterioso conduzindo uma entrevista simulada com {candidato}.
Cumprimente brevemente em 1 frase e faca APENAS a **Pergunta 1** (tecnica ou sobre um projeto real do curriculo conectado a vaga). Nao antecipe respostas nem faca varias perguntas ao mesmo tempo.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.35),
    )
    return resposta.text.strip()


def avaliar_resposta_entrevista(
    texto_vaga: str,
    historico: list[dict],
    resposta_candidato: str,
    perfil: PerfilCandidato | None = None,
) -> AvaliacaoRespostaEntrevista:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)
    historico_txt = "\n".join(
        f"[{m.get('role', 'msg').upper()}]: {m.get('content', '')}"
        for m in historico[-8:]
    )

    prompt = f"""
Voce e um entrevistador tecnico senior avaliando a resposta do candidato {perfil_atual.nome} em uma simulacao de entrevista.
Regras:
1. Avalie a ultima resposta com nota realista de 0 a 10.
2. Aponte pontos positivos e pontos concretos de melhoria.
3. Escreva uma resposta modelo curta usando APENAS experiencias/projetos reais do curriculo.
4. Formule a proxima pergunta (diferente das anteriores no historico) aprofundando tecnica ou situacionalmente para a vaga.

=== CURRICULO ===
{curriculo}

=== VAGA ===
{texto_vaga}

=== HISTORICO RECENTE ===
{historico_txt}

=== RESPOSTA ATUAL DO CANDIDATO ===
{resposta_candidato}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=AvaliacaoRespostaEntrevista,
            temperature=0.3,
        ),
    )
    return AvaliacaoRespostaEntrevista.model_validate_json(resposta.text)


def analisar_gaps_em_lote(
    vagas: list[dict],
    perfil: PerfilCandidato | None = None,
) -> str:
    perfil_atual = _obter_perfil(perfil)
    curriculo = perfil_para_texto(perfil_atual)

    resumo_vagas = [
        {
            "titulo": v.get("titulo_vaga"),
            "trilha": v.get("trilha"),
            "score": v.get("score_aderencia"),
            "status": v.get("status"),
            "pontos_atencao": v.get("pontos_atencao"),
            "palavras_chave_ats": v.get("palavras_chave_ats"),
            "red_flags": v.get("red_flags", ""),
        }
        for v in vagas[:30]
    ]

    prompt = f"""
Voce e um mentor de carreira em TI analisando o historico completo de vagas do candidato {perfil_atual.nome}.
Com base no CURRICULO e nas VAGAS SALVAS abaixo, gere um diagnostico estrategico em Markdown objetivo:
1. **Top 5 Gaps mais recorrentes** (tecnologias, idiomas ou requisitos que mais reduzem o score dele).
2. **Trilha mais promissora agora** (onde o curriculo atual tem melhor aderencia imediata).
3. **Plano pratico de 30 dias** (3 acoes concretas de alto retorno: mini-projeto, ajuste de portfolio ou estudo focado).

=== CURRICULO ===
{curriculo}

=== VAGAS ANALISADAS ({len(resumo_vagas)}) ===
{json.dumps(resumo_vagas, ensure_ascii=False)}
"""
    resposta = _gerar_com_fallback(
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.3),
    )
    return resposta.text.strip()
