from __future__ import annotations

import base64
import email
from email.header import decode_header
from email.message import Message
import imaplib
import json
import os
from pathlib import Path

from bs4 import BeautifulSoup
from dotenv import load_dotenv
import requests

load_dotenv()

REMETENTES_VAGAS = ("linkedin", "indeed", "gupy", "infojobs", "catho", "vagas.com", "ciee", "iel")
GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
GMAIL_CREDENTIALS_PATH = Path("gmail_credentials.json")
GMAIL_TOKEN_PATH = Path("gmail_token.json")


def _caminho_credenciais() -> Path:
    custom = os.getenv("GMAIL_CREDENTIALS_FILE", "").strip()
    return Path(custom) if custom else GMAIL_CREDENTIALS_PATH


def _caminho_token() -> Path:
    custom = os.getenv("GMAIL_TOKEN_FILE", "").strip()
    return Path(custom) if custom else GMAIL_TOKEN_PATH


def gmail_api_configurada() -> bool:
    return _caminho_credenciais().exists() or _caminho_token().exists()


def imap_configurado() -> bool:
    usuario = os.getenv("GMAIL_USER", "").strip()
    senha_app = os.getenv("GMAIL_APP_PASSWORD", "").strip().replace(" ", "")
    return bool(usuario and senha_app)


def status_configuracao_gmail() -> dict:
    api_ok = gmail_api_configurada()
    token_ok = _caminho_token().exists()
    imap_ok = imap_configurado()
    if api_ok:
        modo_rec = "api"
    elif imap_ok:
        modo_rec = "imap"
    else:
        modo_rec = "nenhum"
    return {
        "api_pronta": api_ok,
        "token_ativo": token_ok,
        "imap_pronto": imap_ok,
        "modo_recomendado": modo_rec,
    }


def salvar_credenciais_gmail_json(conteudo_bytes: bytes) -> Path:
    try:
        dados = json.loads(conteudo_bytes.decode("utf-8"))
    except Exception as err:
        raise ValueError("O arquivo selecionado não é um JSON válido.") from err

    bloco = dados.get("installed") or dados.get("web")
    if not isinstance(bloco, dict) or not bloco.get("client_id"):
        raise ValueError(
            "JSON de credenciais OAuth inválido. Baixe o arquivo de 'ID do cliente OAuth (App para computador)' no Google Cloud Console."
        )

    alvo = _caminho_credenciais()
    alvo.write_bytes(conteudo_bytes)
    return alvo


def limpar_token_gmail() -> None:
    token_path = _caminho_token()
    if token_path.exists():
        token_path.unlink()


def _decodificar(valor: str | None) -> str:
    if not valor:
        return ""
    partes = decode_header(valor)
    saida = []
    for texto, enc in partes:
        if isinstance(texto, bytes):
            saida.append(texto.decode(enc or "utf-8", errors="replace"))
        else:
            saida.append(texto)
    return "".join(saida)


def _extrair_corpo_texto(msg: Message) -> str:
    texto_plano = ""
    texto_html = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition", ""))
            if "attachment" in disp:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            conteudo = payload.decode(charset, errors="replace")
            if ctype == "text/plain":
                texto_plano += conteudo + "\n"
            elif ctype == "text/html":
                texto_html += conteudo + "\n"
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            conteudo = payload.decode(charset, errors="replace")
            if msg.get_content_type() == "text/html":
                texto_html = conteudo
            else:
                texto_plano = conteudo

    if texto_plano.strip():
        return texto_plano.strip()
    if texto_html.strip():
        soup = BeautifulSoup(texto_html, "html.parser")
        return soup.get_text(separator="\n", strip=True)
    return ""


def _eh_alerta_vaga(remetente: str, assunto: str) -> bool:
    rem_lower = (remetente or "").lower()
    assunto_lower = (assunto or "").lower()
    return (
        any(r in rem_lower for r in REMETENTES_VAGAS)
        or "vaga" in assunto_lower
        or "estágio" in assunto_lower
        or "estagio" in assunto_lower
    )


def obter_credenciais_gmail_api():
    from google.auth.transport.requests import Request as GoogleAuthRequest
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token_path = _caminho_token()
    creds_path = _caminho_credenciais()
    creds = None

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), [GMAIL_READONLY_SCOPE])

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(GoogleAuthRequest())
        else:
            if not creds_path.exists():
                raise RuntimeError(
                    "Arquivo 'gmail_credentials.json' não encontrado. "
                    "Baixe o JSON OAuth (App para computador) no Google Cloud Console e envie em 'Configurar Gmail' na barra lateral."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), [GMAIL_READONLY_SCOPE])
            creds = flow.run_local_server(port=0, prompt="consent")
        token_path.write_text(creds.to_json(), encoding="utf-8")

    return creds


def buscar_alertas_gmail_api(limite: int = 8) -> list[dict]:
    creds = obter_credenciais_gmail_api()
    headers = {"Authorization": f"Bearer {creds.token}"}

    remetentes_q = " OR ".join(f"from:{r}" for r in REMETENTES_VAGAS)
    query = f"({remetentes_q} OR subject:vaga OR subject:estágio OR subject:estagio) newer_than:45d"

    try:
        resp_list = requests.get(
            f"{GMAIL_API_BASE}/messages",
            headers=headers,
            params={"q": query, "maxResults": max(limite * 2, 15)},
            timeout=15,
        )
    except requests.exceptions.RequestException as err:
        raise RuntimeError(f"Erro de conexão HTTPS com a Gmail API: {err}") from err

    if resp_list.status_code == 401:
        limpar_token_gmail()
        raise RuntimeError(
            "Sessão do Gmail expirou ou foi revogada. Clique novamente em 'Importar Alertas do Gmail' para autorizar."
        )
    if resp_list.status_code >= 400:
        raise RuntimeError(f"Erro na Gmail API (HTTP {resp_list.status_code}): {resp_list.text[:300]}")

    mensagens = resp_list.json().get("messages") or []
    encontrados: list[dict] = []

    for item in mensagens:
        if len(encontrados) >= limite:
            break
        msg_id = item.get("id")
        if not msg_id:
            continue

        resp_msg = requests.get(
            f"{GMAIL_API_BASE}/messages/{msg_id}",
            headers=headers,
            params={"format": "raw"},
            timeout=15,
        )
        if resp_msg.status_code != 200:
            continue

        raw_b64 = resp_msg.json().get("raw")
        if not raw_b64:
            continue

        padding = "=" * (-len(raw_b64) % 4)
        raw_bytes = base64.urlsafe_b64decode(raw_b64 + padding)
        msg = email.message_from_bytes(raw_bytes)

        remetente = _decodificar(msg.get("From", "")).lower()
        assunto = _decodificar(msg.get("Subject", ""))

        if _eh_alerta_vaga(remetente, assunto):
            corpo = _extrair_corpo_texto(msg)
            if len(corpo) > 120:
                encontrados.append(
                    {
                        "assunto": assunto,
                        "remetente": remetente,
                        "texto": f"Assunto: {assunto}\nRemetente: {remetente}\n\n{corpo[:6000]}",
                    }
                )

    return encontrados


def buscar_alertas_imap(limite: int = 8) -> list[dict]:
    usuario = os.getenv("GMAIL_USER", "").strip()
    senha_app = os.getenv("GMAIL_APP_PASSWORD", "").strip().replace(" ", "")
    if not usuario or not senha_app:
        raise RuntimeError(
            "Configure GMAIL_USER e GMAIL_APP_PASSWORD (Senha de App do Google) no arquivo .env."
        )

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com", timeout=15)
    except TimeoutError as err:
        raise RuntimeError(
            "Tempo esgotado ao conectar em imap.gmail.com (porta 993 bloqueada nesta rede). "
            "Use o modo 'Gmail API (HTTPS 443)' enviando o arquivo gmail_credentials.json em 'Configurar Gmail'."
        ) from err
    try:
        mail.login(usuario, senha_app)
        mail.select("INBOX", readonly=True)

        status, dados = mail.search(None, "ALL")
        if status != "OK" or not dados[0]:
            return []

        ids = dados[0].split()[-40:]  # olha os 40 emails mais recentes
        encontrados: list[dict] = []

        for msg_id in reversed(ids):
            if len(encontrados) >= limite:
                break

            # Lê apenas cabeçalhos (From/Subject) primeiro para evitar baixar anexos desnecessários
            _, hdr_data = mail.fetch(msg_id, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
            if not hdr_data or not isinstance(hdr_data[0], tuple):
                continue
            hdr_msg = email.message_from_bytes(hdr_data[0][1])

            remetente = _decodificar(hdr_msg.get("From", "")).lower()
            assunto = _decodificar(hdr_msg.get("Subject", ""))

            if not _eh_alerta_vaga(remetente, assunto):
                continue

            _, msg_data = mail.fetch(msg_id, "(RFC822)")
            if not msg_data or not isinstance(msg_data[0], tuple):
                continue
            msg = email.message_from_bytes(msg_data[0][1])

            corpo = _extrair_corpo_texto(msg)
            if len(corpo) > 120:
                encontrados.append(
                    {
                        "assunto": assunto,
                        "remetente": remetente,
                        "texto": f"Assunto: {assunto}\nRemetente: {remetente}\n\n{corpo[:6000]}",
                    }
                )

        return encontrados
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def buscar_alertas_email(limite: int = 8, modo: str = "auto") -> list[dict]:
    modo_limpo = (modo or "auto").strip().lower()
    if modo_limpo == "api":
        return buscar_alertas_gmail_api(limite=limite)
    if modo_limpo == "imap":
        return buscar_alertas_imap(limite=limite)

    if gmail_api_configurada():
        return buscar_alertas_gmail_api(limite=limite)
    if imap_configurado():
        return buscar_alertas_imap(limite=limite)

    raise RuntimeError(
        "Configure o Gmail por uma das opções: "
        "(1) Envie 'gmail_credentials.json' para usar a Gmail API via HTTPS (porta 443, funciona em qualquer rede), ou "
        "(2) Configure GMAIL_USER e GMAIL_APP_PASSWORD no arquivo .env para usar IMAP."
    )
