# Extensão de Navegador — Copiloto de Vagas TI (Chrome / Edge)

Envia vagas diretamente do LinkedIn, Gupy, Indeed, InfoJobs ou qualquer site aberto no navegador para o seu Copiloto local — **mesmo em páginas que exigem login**.

## Como instalar (Modo Desenvolvedor)

1. Inicie a API local do projeto:
   ```powershell
   python -m uvicorn api:app --host 127.0.0.1 --port 8000
   ```
2. No Chrome abra `chrome://extensions` (ou no Edge abra `edge://extensions`).
3. Ative o **Modo do desenvolvedor** (canto superior direito).
4. Clique em **Carregar sem compactação** (*Load unpacked*) e selecione a pasta `browser_extension/` deste projeto.
5. Fixe a extensão na barra do navegador, abra qualquer vaga e clique em **🚀 Enviar Vaga desta Aba**.
