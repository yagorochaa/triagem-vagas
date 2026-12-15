const DEFAULT_API = "http://127.0.0.1:8000";
const STREAMLIT_URL = "http://localhost:8501";

const apiStatusEl = document.getElementById("api-status");
const apiUrlInput = document.getElementById("api-url");
const btnEnviar = document.getElementById("btn-enviar");
const btnPainel = document.getElementById("btn-painel");
const resultadoEl = document.getElementById("resultado");

function getApiBase() {
  return (apiUrlInput.value || DEFAULT_API).trim().replace(/\/+$/, "");
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function verificarApi() {
  const base = getApiBase();
  try {
    const resp = await fetch(`${base}/health`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    apiStatusEl.className = "status ok";
    apiStatusEl.textContent = `Conectado • ${data.perfil} (${data.total_vagas} vagas)`;
  } catch (_err) {
    apiStatusEl.className = "status err";
    apiStatusEl.textContent = "API offline. Rode: python -m uvicorn api:app --port 8000";
  }
}

function extrairTextoDaPagina() {
  const selecao = window.getSelection ? window.getSelection().toString().trim() : "";
  if (selecao.length >= 80) {
    return {
      url: window.location.href,
      texto: `Título da aba: ${document.title}\nLink: ${window.location.href}\n\n${selecao}`,
    };
  }
  const alvo = document.querySelector("main") || document.querySelector("article") || document.body;
  const textoBruto = (alvo ? alvo.innerText : document.body.innerText) || "";
  return {
    url: window.location.href,
    texto: `Título da aba: ${document.title}\nLink: ${window.location.href}\n\n${textoBruto.slice(0, 12000)}`,
  };
}

chrome.storage.local.get(["apiUrl"], (items) => {
  if (items.apiUrl) {
    apiUrlInput.value = items.apiUrl;
  }
  verificarApi();
});

apiUrlInput.addEventListener("change", () => {
  chrome.storage.local.set({ apiUrl: getApiBase() });
  verificarApi();
});

btnPainel.addEventListener("click", () => {
  chrome.tabs.create({ url: STREAMLIT_URL });
});

btnEnviar.addEventListener("click", async () => {
  btnEnviar.disabled = true;
  btnEnviar.textContent = "⏳ Analisando vaga com IA...";
  resultadoEl.style.display = "none";

  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.id) throw new Error("Não foi possível acessar a aba ativa.");

    const [injecao] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: extrairTextoDaPagina,
    });

    const captura = injecao.result;
    if (!captura || !captura.texto || captura.texto.trim().length < 40) {
      throw new Error("Pouco texto encontrado nesta página.");
    }

    const resp = await fetch(`${getApiBase()}/vagas`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto: captura.texto, link: captura.url }),
    });

    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.detail || `Erro HTTP ${resp.status}`);
    }

    const compat = data.compativel_horario_local ? "✅ Compatível" : "⚠️ Conferir turno/local";
    const statusLabel = data.status === "duplicate" ? "ℹ️ Já estava salva" : "✅ Salva no Copiloto";
    const rfHtml =
      data.red_flags && data.red_flags.length > 0
        ? `<div class="rf">🚩 <strong>Red Flags:</strong> ${data.red_flags.map(escapeHtml).join(" • ")}</div>`
        : "";

    resultadoEl.innerHTML = `
      <div>${statusLabel}</div>
      <div class="score">${escapeHtml(data.score_aderencia)}% • ${escapeHtml(data.trilha)}</div>
      <div><strong>${escapeHtml(data.titulo_vaga)}</strong> — ${escapeHtml(data.empresa)}</div>
      <div>${compat} • 💰 ${escapeHtml(data.bolsa_ou_salario || "Não informado")}</div>
      ${rfHtml}
    `;
    resultadoEl.style.display = "block";
    verificarApi();
  } catch (err) {
    resultadoEl.innerHTML = `<div class="rf">❌ ${escapeHtml(err.message)}</div>`;
    resultadoEl.style.display = "block";
  } finally {
    btnEnviar.disabled = false;
    btnEnviar.textContent = "🚀 Enviar Vaga desta Aba";
  }
});
