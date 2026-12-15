# 🎯 Copiloto Inteligente de Triagem e Candidaturas em TI

Sistema local em **Python + Streamlit + FastAPI + Google Gemini API + SQLite + Docker** desenvolvido para acelerar a busca por oportunidades em Tecnologia da Informação, cruzando requisitos de vagas com currículo e portfólio técnico.

## Funcionalidades
1. **Perfil Único Editável (`perfil.json`):** Fonte única de verdade para dados pessoais, regras de triagem, experiências, formação, projetos e competências — editável direto na aba **👤 Meu Perfil & Currículo** (com exportação/importação JSON e sincronização automática com `curriculo.txt`, IA e PDF).
2. **Ingestão Multi-canal:**
   - **Scraping por URL (`scraper.py`):** Cole o link da vaga (suporte a `JSON-LD JobPosting` + fallback HTML e aviso amigável para sites com login).
   - **Clipboard (`Ctrl+C`)**, **Texto Manual**, **Gmail (API HTTPS porta 443 ou IMAP porta 993)** e **Extensão Chrome/Edge** conectada via FastAPI.
3. **Triagem Estruturada com IA + Red Flags (`engine.py`):** Calcula score de aderência (0–100%), trilha, compatibilidade de turno/local, **bolsa/salário**, **carga horária**, **benefícios** e detecta **🚩 Red Flags** automaticamente.
4. **Editor Rápido + Pré-visualização + Currículo PDF (PT / EN):** Edite objetivo, resumo, palavras-chave ATS e escolha a ordem dos 3 projetos na tela com prévia visual instantânea, além de tradução completa e download do **Resume PDF em Inglês (EN)**.
5. **Copiloto de Formulários, Carta de Apresentação e E-mail (PT / EN):** Gera respostas para Gupy/LinkedIn, Carta de Apresentação e E-mail de Candidatura (Assunto + Corpo) em Português ou Inglês.
6. **Agenda & Follow-up Automático:** Registra datas de candidatura, entrevistas agendadas, contato do recrutador e notas, exibindo alertas no topo do painel para vagas há 7+ dias sem resposta com gerador de mensagem de follow-up por IA.
7. **Simulador de Entrevista Interativo (Chat + Feedback) & Roteiro:** Treine 1 pergunta por vez recebendo **nota (0–10)**, pontos positivos, pontos de melhoria e resposta modelo — além do roteiro completo em Markdown.
8. **Analytics & Análise de Gaps em Lote:** Dashboard com distribuição de scores, conversão por trilha, ranking de gaps recorrentes, palavras-chave ATS e diagnóstico estratégico de 30 dias com IA.
9. **API FastAPI + Extensão Chrome/Edge (`api.py` + `browser_extension/`):** Envie qualquer vaga aberta no navegador (inclusive LinkedIn/Gupy logados) com 1 clique.
10. **Docker & Docker Compose:** Suba o painel Streamlit e a API FastAPI juntos com `docker compose up --build`.
11. **Testes Automatizados (`pytest`) + CI no GitHub Actions:** Cobertura dos módulos críticos em `tests/` rodando automaticamente a cada push/PR.

## Como executar localmente

1. Copie `.env.example` para `.env` e preencha `GEMINI_API_KEY` (e opcionalmente `GMAIL_USER` / `GMAIL_APP_PASSWORD`).
2. Instale as dependências:
   ```powershell
   pip install -r requirements.txt
   ```
3. Inicie o painel Streamlit:
   ```powershell
   python -m streamlit run app.py
   ```
4. *(Opcional — para usar a extensão de navegador)* Inicie a API FastAPI em outro terminal:
   ```powershell
   python -m uvicorn api:app --host 127.0.0.1 --port 8000
   ```
   Depois carregue a pasta `browser_extension/` em `chrome://extensions` ou `edge://extensions` (veja [browser_extension/README.md](browser_extension/README.md)).

## Como executar com Docker

```powershell
docker compose up --build
```
- Painel Streamlit: `http://localhost:8501`
- API FastAPI (docs Swagger): `http://localhost:8000/docs`

## Como rodar os testes

```powershell
pip install -r requirements-dev.txt
python -m pytest -v
```
