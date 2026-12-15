import base64
from email.message import EmailMessage
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
import ingestor_email


def test_decodificar_e_extrair_corpo_html():
    assert ingestor_email._decodificar("=?UTF-8?Q?Vaga_de_Est=C3=A1gio?=") == "Vaga de Estágio"

    msg = EmailMessage()
    msg["From"] = "alertas@linkedin.com"
    msg["Subject"] = "Nova vaga de estágio em TI"
    msg.add_alternative("<html><body><h1>Estágio Python</h1><p>Detalhes da vaga.</p></body></html>", subtype="html")

    corpo = ingestor_email._extrair_corpo_texto(msg)
    assert "Estágio Python" in corpo
    assert "Detalhes da vaga." in corpo


def test_buscar_alertas_sem_credenciais(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GMAIL_USER", raising=False)
    monkeypatch.delenv("GMAIL_APP_PASSWORD", raising=False)
    monkeypatch.setattr(ingestor_email, "GMAIL_CREDENTIALS_PATH", tmp_path / "missing_creds.json")
    monkeypatch.setattr(ingestor_email, "GMAIL_TOKEN_PATH", tmp_path / "missing_token.json")
    with pytest.raises(RuntimeError, match="gmail_credentials.json"):
        ingestor_email.buscar_alertas_email()


def test_salvar_credenciais_gmail_json_valida(tmp_path: Path, monkeypatch):
    creds_file = tmp_path / "gmail_credentials.json"
    monkeypatch.setattr(ingestor_email, "GMAIL_CREDENTIALS_PATH", creds_file)

    with pytest.raises(ValueError, match="JSON válido"):
        ingestor_email.salvar_credenciais_gmail_json(b"nao-e-json")

    with pytest.raises(ValueError, match="OAuth inválido"):
        ingestor_email.salvar_credenciais_gmail_json(json.dumps({"outro": 1}).encode("utf-8"))

    valido = json.dumps({"installed": {"client_id": "123.apps.googleusercontent.com"}}).encode("utf-8")
    salvo = ingestor_email.salvar_credenciais_gmail_json(valido)
    assert salvo == creds_file
    assert creds_file.exists()


def test_buscar_alertas_gmail_api_https(tmp_path: Path, monkeypatch):
    creds_file = tmp_path / "gmail_credentials.json"
    creds_file.write_text('{"installed":{"client_id":"abc"}}', encoding="utf-8")
    monkeypatch.setattr(ingestor_email, "GMAIL_CREDENTIALS_PATH", creds_file)
    monkeypatch.setattr(ingestor_email, "GMAIL_TOKEN_PATH", tmp_path / "gmail_token.json")

    msg = EmailMessage()
    msg["From"] = "jobalerts-noreply@linkedin.com"
    msg["Subject"] = "Nova vaga: Estágio em Ciência da Computação"
    msg.set_content(
        "Oportunidade de estágio em desenvolvimento Python, TypeScript, Docker e SQL em Belém/PA ou remoto com bolsa-auxílio e horário flexível."
    )
    raw_b64 = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")

    resp_list = MagicMock(status_code=200)
    resp_list.json.return_value = {"messages": [{"id": "m1"}]}
    resp_msg = MagicMock(status_code=200)
    resp_msg.json.return_value = {"raw": raw_b64}

    fake_creds = SimpleNamespace(token="fake-access-token")

    with patch("ingestor_email.obter_credenciais_gmail_api", return_value=fake_creds), patch(
        "ingestor_email.requests.get", side_effect=[resp_list, resp_msg]
    ):
        # Modo auto deve priorizar a Gmail API (HTTPS 443) quando credenciais existem
        resultados = ingestor_email.buscar_alertas_email(limite=5, modo="auto")

    assert len(resultados) == 1
    assert "linkedin.com" in resultados[0]["remetente"]
    assert "Estágio em Ciência da Computação" in resultados[0]["assunto"]


def test_buscar_alertas_imap_garante_logout_com_mock(monkeypatch):
    monkeypatch.setenv("GMAIL_USER", "teste@gmail.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "abcd efgh ijkl mnop")

    msg = EmailMessage()
    msg["From"] = "jobs@gupy.io"
    msg["Subject"] = "Nova vaga de estagio backend"
    msg.set_content(
        "Descrição completa da vaga de estágio em desenvolvimento Python com mais de cento e vinte caracteres para passar no filtro mínimo de tamanho."
    )

    fake_imap = MagicMock()
    fake_imap.search.return_value = ("OK", [b"1"])
    fake_imap.fetch.return_value = ("OK", [(b"1 (RFC822)", msg.as_bytes())])

    with patch("ingestor_email.imaplib.IMAP4_SSL", return_value=fake_imap):
        resultados = ingestor_email.buscar_alertas_email(limite=5, modo="imap")

    assert len(resultados) == 1
    assert "gupy.io" in resultados[0]["remetente"]
    fake_imap.logout.assert_called_once()
