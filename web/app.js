const statusEl = document.getElementById("status");
const makeoverForm = document.getElementById("makeoverForm");
const imageInput = document.getElementById("imageInput");
const promptInput = document.getElementById("promptInput");
const variantsInput = document.getElementById("variantsInput");
const generateBtn = document.getElementById("generateBtn");
const analysisBox = document.getElementById("analysisBox");
const resultGrid = document.getElementById("resultGrid");
const galleryGrid = document.getElementById("galleryGrid");

function setBusy(busy) {
  generateBtn.disabled = busy;
  generateBtn.textContent = busy ? "Generando..." : "Generar propuestas";
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderAnalysis(analysis) {
  const styles = (analysis.styles || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("");
  const tips = (analysis.care_tips || []).map((t) => `<li>${escapeHtml(t)}</li>`).join("");

  analysisBox.innerHTML = `
    <strong>Forma de rostro:</strong> ${escapeHtml(analysis.face_shape || "No detectado")}<br/>
    <strong>Tono/recomendación:</strong> ${escapeHtml(analysis.tone || "No detectado")}<br/>
    <strong>Estilos sugeridos:</strong>
    <ul>${styles || "<li>Sin estilos sugeridos</li>"}</ul>
    <strong>Tips de mantenimiento:</strong>
    <ul>${tips || "<li>Sin tips</li>"}</ul>
  `;
}

function cardTemplate(item, titlePrefix = "Variante") {
  return `
    <article class="card-item">
      <img src="${item.url}" alt="${titlePrefix} ${item.variant}" />
      <div class="card-body">
        <div class="meta">
          <span>${titlePrefix} ${item.variant}</span>
          <span>${escapeHtml(item.style || "-")}</span>
        </div>
        <a href="${item.url}" download="${item.downloadName || item.name || "imagen.png"}">Descargar</a>
      </div>
    </article>
  `;
}

function renderResults(items) {
  if (!items.length) {
    resultGrid.innerHTML = "<p>No hay variantes aún.</p>";
    return;
  }
  resultGrid.innerHTML = items.map((item) => cardTemplate(item, "Variante")).join("");
}

function renderGallery(items) {
  if (!items.length) {
    galleryGrid.innerHTML = "<p>Galería vacía.</p>";
    return;
  }

  galleryGrid.innerHTML = items
    .map(
      (item) => `
      <article class="card-item">
        <img src="${item.url}" alt="Galería ${item.variant}" />
        <div class="card-body">
          <div class="meta">
            <span>Reciente</span>
            <span>${escapeHtml(item.variant)}</span>
          </div>
          <a href="${item.url}" download="${item.name}">Descargar</a>
        </div>
      </article>
    `
    )
    .join("");
}

async function loadGallery() {
  try {
    const response = await fetch("/api/gallery");
    const data = await response.json();
    if (!response.ok || !data.ok) {
      renderGallery([]);
      return;
    }
    renderGallery(data.items || []);
  } catch {
    renderGallery([]);
  }
}

makeoverForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = imageInput.files?.[0];
  if (!file) {
    analysisBox.textContent = "Selecciona una imagen de rostro.";
    return;
  }

  const formData = new FormData();
  formData.append("image", file);
  formData.append("prompt", promptInput.value.trim());
  formData.append("variants", variantsInput.value);

  setBusy(true);
  analysisBox.textContent = "Preparando estilos y generando variantes en GPU local...";

  try {
    const response = await fetch("/api/makeover", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();

    if (!response.ok || !data.ok) {
      analysisBox.textContent = data.error || "No se pudo generar el makeover.";
      return;
    }

    renderAnalysis(data.analysis || {});
    renderResults(data.variants || []);
    await loadGallery();
  } catch (error) {
    analysisBox.textContent = `Error de red: ${error.message}`;
  } finally {
    setBusy(false);
  }
});

async function boot() {
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    if (!data.ok) {
      statusEl.textContent = "Backend no disponible";
      return;
    }

    const state = data.sdOnline ? "online" : "offline";
    statusEl.textContent = `Motor local: ${state} | API: ${data.sdApi}`;

    if (!data.sdOnline && data.statusMessage) {
      analysisBox.textContent = `No encuentro Automatic1111: ${data.statusMessage}`;
    }
  } catch {
    statusEl.textContent = "Backend no disponible";
  }

  renderResults([]);
  await loadGallery();
}

boot();
