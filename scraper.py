from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import json
import re
import socket
from urllib.parse import urlparse

from bs4 import BeautifulSoup
import requests

HEADERS_PADRAO = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

SINAIS_LOGIN_BLOQUEIO = (
    "authwall",
    "faça login",
    "faca login",
    "sign in to view",
    "join linkedin",
    "just a moment...",
    "enable javascript and cookies",
    "verify you are human",
    "attention required! | cloudflare",
)


@dataclass
class ResultadoScraping:
    url: str
    titulo_detectado: str
    texto: str
    origem: str
    aviso: str = ""


def validar_url_publica(url: str) -> str:
    url_limpa = (url or "").strip()
    if not url_limpa:
        raise ValueError("Informe uma URL válida da vaga.")
    if not url_limpa.startswith(("http://", "https://")):
        url_limpa = "https://" + url_limpa

    parsed = urlparse(url_limpa)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValueError("URL inválida. Use o formato https://site.com/vaga.")

    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local"):
        raise ValueError("URLs locais não são permitidas para scraping externo.")

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("Endereços IP privados não são permitidos.")
    except ValueError as err:
        # Hostname comum (não IP literal) — segue adiante, mas propaga se for erro de IP privado
        if "privados" in str(err):
            raise

    return url_limpa


def _limpar_html_para_texto(html_ou_texto: str) -> str:
    if not html_ou_texto:
        return ""
    soup = BeautifulSoup(html_ou_texto, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()
    texto = soup.get_text(separator="\n", strip=True)
    linhas = [re.sub(r"\s+", " ", ln).strip() for ln in texto.splitlines()]
    linhas_filtradas = [ln for ln in linhas if ln]
    return "\n".join(linhas_filtradas)


def _extrair_job_posting_jsonld(soup: BeautifulSoup) -> dict | None:
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        candidatos: list[dict] = []
        if isinstance(data, dict):
            if "@graph" in data and isinstance(data["@graph"], list):
                candidatos.extend(item for item in data["@graph"] if isinstance(item, dict))
            candidatos.append(data)
        elif isinstance(data, list):
            candidatos.extend(item for item in data if isinstance(item, dict))

        for item in candidatos:
            tipo = item.get("@type")
            tipos = tipo if isinstance(tipo, list) else [tipo]
            if any(isinstance(t, str) and t.lower() == "jobposting" for t in tipos):
                return item
    return None


def _formatar_jsonld(job: dict, url: str) -> ResultadoScraping:
    titulo = str(job.get("title") or "").strip()
    org = job.get("hiringOrganization")
    empresa = ""
    if isinstance(org, dict):
        empresa = str(org.get("name") or "").strip()
    elif isinstance(org, str):
        empresa = org.strip()

    local_partes: list[str] = []
    loc = job.get("jobLocation")
    if isinstance(loc, list) and loc:
        loc = loc[0]
    if isinstance(loc, dict):
        addr = loc.get("address")
        if isinstance(addr, dict):
            for campo in ("addressLocality", "addressRegion", "addressCountry"):
                val = addr.get(campo)
                if isinstance(val, str) and val.strip():
                    local_partes.append(val.strip())
    if str(job.get("jobLocationType") or "").upper() == "TELECOMMUTE":
        local_partes.append("Remoto")

    modelo = job.get("employmentType")
    if isinstance(modelo, list):
        modelo_str = ", ".join(str(m) for m in modelo)
    else:
        modelo_str = str(modelo or "").strip()

    salario_str = ""
    sal = job.get("baseSalary")
    if isinstance(sal, dict):
        val = sal.get("value")
        moeda = sal.get("currency", "")
        if isinstance(val, dict):
            min_v = val.get("minValue")
            max_v = val.get("maxValue")
            unico = val.get("value")
            if min_v and max_v:
                salario_str = f"{moeda} {min_v} - {max_v}".strip()
            elif unico:
                salario_str = f"{moeda} {unico}".strip()
        elif val:
            salario_str = f"{moeda} {val}".strip()

    descricao = _limpar_html_para_texto(str(job.get("description") or ""))
    cabecalho = [f"Link: {url}"]
    if titulo:
        cabecalho.append(f"Título: {titulo}")
    if empresa:
        cabecalho.append(f"Empresa: {empresa}")
    if local_partes:
        cabecalho.append(f"Localidade: {', '.join(local_partes)}")
    if modelo_str:
        cabecalho.append(f"Tipo: {modelo_str}")
    if salario_str:
        cabecalho.append(f"Salário/Bolsa: {salario_str}")

    texto_final = "\n".join(cabecalho) + "\n\n" + descricao
    return ResultadoScraping(
        url=url,
        titulo_detectado=titulo or "Vaga extraída via JSON-LD",
        texto=texto_final[:12000].strip(),
        origem="json-ld",
    )


def extrair_vaga_de_html(html: str, url: str) -> ResultadoScraping:
    soup = BeautifulSoup(html or "", "html.parser")

    # 1. Tenta JSON-LD estruturado (JobPosting) — muito comum em Gupy, Greenhouse, Lever, InfoJobs
    job_ld = _extrair_job_posting_jsonld(soup)
    if job_ld and len(_limpar_html_para_texto(str(job_ld.get("description") or ""))) >= 80:
        return _formatar_jsonld(job_ld, url)

    # 2. Fallback para conteúdo principal da página
    titulo = ""
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        titulo = str(og_title["content"]).strip()
    elif soup.title and soup.title.string:
        titulo = soup.title.string.strip()

    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "form"]):
        tag.decompose()

    container = soup.find("main") or soup.find("article") or soup.body or soup
    texto_corpo = _limpar_html_para_texto(str(container))

    texto_lower = (titulo + "\n" + texto_corpo[:1500]).lower()
    if any(sinal in texto_lower for sinal in SINAIS_LOGIN_BLOQUEIO) and len(texto_corpo) < 900:
        raise RuntimeError(
            "Este site exige login ou bloqueou acesso automático (ex.: LinkedIn/Cloudflare). "
            "Use o botão 'Colar do Ctrl+C', cole o texto manualmente ou envie pela extensão do navegador."
        )

    if len(texto_corpo) < 120:
        raise RuntimeError(
            "Não foi possível extrair texto suficiente desta URL (a página pode renderizar via JavaScript ou exigir login). "
            "Copie o texto da vaga manualmente ou use a extensão do navegador."
        )

    cabecalho = f"Link: {url}\n"
    if titulo:
        cabecalho += f"Título da página: {titulo}\n"
    return ResultadoScraping(
        url=url,
        titulo_detectado=titulo or "Vaga extraída da página",
        texto=(cabecalho + "\n" + texto_corpo)[:12000].strip(),
        origem="html",
    )


def extrair_vaga_por_url(url: str, timeout: int = 12) -> ResultadoScraping:
    url_validada = validar_url_publica(url)
    try:
        resp = requests.get(url_validada, headers=HEADERS_PADRAO, timeout=timeout, allow_redirects=True)
    except requests.exceptions.Timeout as err:
        raise RuntimeError("Tempo esgotado ao acessar a URL da vaga. Tente colar o texto manualmente.") from err
    except (requests.exceptions.RequestException, socket.error) as err:
        raise RuntimeError(f"Não foi possível acessar a URL: {err}") from err

    if resp.status_code in (401, 403, 429, 999):
        raise RuntimeError(
            f"O site recusou acesso automático (HTTP {resp.status_code}, comum no LinkedIn/Gupy autenticado). "
            "Copie o texto da vaga (Ctrl+C) ou use a extensão do navegador."
        )
    if resp.status_code >= 400:
        raise RuntimeError(f"Erro ao carregar a página da vaga (HTTP {resp.status_code}).")

    resp.encoding = resp.apparent_encoding or "utf-8"
    return extrair_vaga_de_html(resp.text, url=resp.url or url_validada)
