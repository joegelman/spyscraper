const stages = [...document.querySelectorAll("[data-stage]")];
const traceItems = [...document.querySelectorAll(".trace li")];
const message = document.querySelector("#message");
const themeList = document.querySelector("#theme-list");
const themeTemplate = document.querySelector("#theme-row-template");
const setupView = document.querySelector("#setup-view");
const workflowView = document.querySelector("#workflow-view");
const setupForm = document.querySelector("#setup-form");
const setupKeyInput = document.querySelector("#openai-api-key");
const setupStatus = document.querySelector("#setup-status");
const rotateKeyButton = document.querySelector("#rotate-key");
const cancelSetupButton = document.querySelector("#cancel-setup");
let currentStep = 1;
let pollTimer = null;
let isConfigured = false;

function showMessage(text = "") { message.textContent = text; }

function showWorkflow() {
  setupView.hidden = true;
  workflowView.hidden = false;
  rotateKeyButton.hidden = false;
}

function showSetup() {
  workflowView.hidden = true;
  setupView.hidden = false;
  rotateKeyButton.hidden = true;
  cancelSetupButton.hidden = !isConfigured;
  setupStatus.textContent = "";
  setupKeyInput.focus();
}

async function loadSetupStatus() {
  try {
    const response = await fetch("/api/setup");
    const data = await response.json();
    if (!response.ok || typeof data.configured !== "boolean") throw new Error("Could not check AI report setup.");
    isConfigured = data.configured;
    if (isConfigured) showWorkflow();
    else showSetup();
  } catch (error) {
    showSetup();
    setupStatus.textContent = "Could not check AI report setup. Enter a key to continue.";
  }
}

function showStep(step) {
  currentStep = step;
  stages.forEach((stage) => {
    const visible = Number(stage.dataset.stage) === step;
    stage.hidden = !visible;
    stage.classList.toggle("is-visible", visible);
  });
  traceItems.forEach((item, index) => {
    item.classList.toggle("is-active", index + 1 === step);
    item.classList.toggle("is-complete", index + 1 < step);
  });
  const fill = document.querySelector("#trace-fill");
  const percent = ((step - 1) / 4) * 100;
  if (window.matchMedia("(max-width: 760px)").matches) fill.style.width = `${percent}%`;
  else fill.style.height = `${percent}%`;
  showMessage();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function domains() {
  return [...new Set(document.querySelector("#domains").value.split(/\n|,/).map((v) => v.trim()).filter(Boolean))];
}

function addTheme(name = "", phrases = "") {
  const row = themeTemplate.content.firstElementChild.cloneNode(true);
  row.querySelector(".theme-name").value = name;
  row.querySelector(".theme-phrases").value = phrases;
  row.querySelector(".remove-theme").addEventListener("click", () => {
    if (themeList.children.length > 1) row.remove();
  });
  themeList.append(row);
}

function themes() {
  return [...themeList.querySelectorAll(".theme-row")].map((row) => ({
    name: row.querySelector(".theme-name").value.trim(),
    phrases: row.querySelector(".theme-phrases").value.split(",").map((v) => v.trim()).filter(Boolean),
  }));
}

function populateFocus() {
  const select = document.querySelector("#focus-domain");
  const previous = select.value;
  select.innerHTML = '<option value="">None</option>';
  domains().forEach((domain) => select.add(new Option(domain, domain)));
  if ([...select.options].some((option) => option.value === previous)) select.value = previous;
}

function validateStep(step) {
  if (step === 1 && (domains().length < 2 || domains().length > 10)) throw new Error("Enter between 2 and 10 domains.");
  if (step === 2) {
    const values = themes();
    if (!values.length || values.some((theme) => !theme.name || !theme.phrases.length)) throw new Error("Every theme needs a name and at least one phrase.");
    const unique = new Set(values.map((theme) => theme.name.toLowerCase()));
    if (unique.size !== values.length) throw new Error("Theme names must be unique.");
  }
}

function payload() {
  return {
    domains: domains(),
    mode: document.querySelector('input[name="mode"]:checked').value,
    max_pages: Number(document.querySelector("#max-pages").value),
    delay: Number(document.querySelector("#crawl-delay").value),
    themes: themes(),
    focus_domain: document.querySelector("#focus-domain").value || null,
  };
}

function renderReview() {
  const data = payload();
  const blocks = [
    ["Field", `${data.domains.length} domains`, data.domains],
    ["Mode", data.mode === "sample" ? "Demo run" : "Main run", [`${data.max_pages} pages/site`, `${data.delay}s delay`]],
    ["Language", `${data.themes.length} themes`, data.themes.map((item) => item.name)],
    ["Focus", data.focus_domain || "No highlighted domain", ["Workbook + 2 charts"]],
  ];
  document.querySelector("#review-grid").innerHTML = blocks.map(([label, title, items]) =>
    `<div class="review-block"><span>${label}</span><strong>${title}</strong><ul>${items.map((item) => `<li>${item}</li>`).join("")}</ul></div>`
  ).join("");
}

function renderDomainStatus(items) {
  document.querySelector("#domain-status").innerHTML = items.map((item) =>
    `<li class="status-${item.status}"><span class="status-dot"></span><b>${item.name}</b><em>${item.status}</em></li>`
  ).join("");
}

function renderProgress(job) {
  document.querySelector("#meter-fill").style.width = `${job.progress}%`;
  document.querySelector("#progress-value").textContent = `${job.progress}%`;
  document.querySelector("#run-message").textContent = job.message;
  renderDomainStatus(job.domains);
}

function renderResults(job) {
  document.querySelector("#workbook-download").href = job.outputs.workbook.url;
  document.querySelector("#bundle-download").href = job.outputs.all_outputs.url;
  document.querySelector("#saturation-preview").src = `${job.outputs.saturation.url}?v=${Date.now()}`;
  document.querySelector("#timeline-preview").src = `${job.outputs.timeline.url}?v=${Date.now()}`;
  document.querySelector("#ai-status").textContent = `AI: ${job.ai_status || "not requested"}`;
  const list = document.querySelector("#output-list");
  list.replaceChildren();
  Object.entries(job.outputs)
    .filter(([key]) => !["saturation", "timeline"].includes(key))
    .sort(([, a], [, b]) => a.label.localeCompare(b.label))
    .forEach(([, output]) => {
      const item = document.createElement("li");
      const label = document.createElement("span");
      const link = document.createElement("a");
      label.textContent = output.label;
      link.href = output.url;
      link.textContent = "Download";
      item.append(label, link);
      list.append(item);
    });
  showStep(5);
}

async function poll(url) {
  try {
    const response = await fetch(url);
    const job = await response.json();
    if (!response.ok) throw new Error(job.error || "Could not read run status.");
    renderProgress(job);
    if (job.status === "completed") return renderResults(job);
    if (job.status === "failed") throw new Error(job.error || "The run failed.");
    pollTimer = window.setTimeout(() => poll(url), 1000);
  } catch (error) {
    showMessage(error.message);
    document.querySelector("#run-message").textContent = "Run stopped";
  }
}

document.querySelectorAll("[data-next]").forEach((button) => button.addEventListener("click", () => {
  try {
    validateStep(currentStep);
    if (currentStep === 1) populateFocus();
    if (currentStep === 2) renderReview();
    showStep(currentStep + 1);
  } catch (error) { showMessage(error.message); }
}));
document.querySelectorAll("[data-back]").forEach((button) => button.addEventListener("click", () => showStep(currentStep - 1)));
document.querySelector("#add-theme").addEventListener("click", () => addTheme());
rotateKeyButton.addEventListener("click", showSetup);
cancelSetupButton.addEventListener("click", showWorkflow);
setupForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setupStatus.textContent = "Saving key…";
  try {
    const response = await fetch("/api/setup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ openai_api_key: setupKeyInput.value }),
    });
    const data = await response.json();
    if (!response.ok || !data.configured) throw new Error(data.error || "Could not save the API key.");
    isConfigured = true;
    setupStatus.textContent = "AI reports enabled.";
    showWorkflow();
  } catch (error) {
    setupStatus.textContent = error.message;
  } finally {
    setupKeyInput.value = "";
  }
});
document.querySelector("#start-run").addEventListener("click", async () => {
  showStep(4);
  renderDomainStatus(domains().map((name) => ({ name, status: "waiting" })));
  try {
    const response = await fetch("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload()) });
    const job = await response.json();
    if (!response.ok) throw new Error(job.error || "Could not start the run.");
    renderProgress(job);
    poll(job.status_url);
  } catch (error) { showMessage(error.message); document.querySelector("#run-message").textContent = "Run did not start"; }
});
document.querySelector("#new-run").addEventListener("click", () => { if (pollTimer) clearTimeout(pollTimer); showStep(1); });
window.addEventListener("resize", () => showStep(currentStep));

addTheme("Speed framing", "fast, instant, real-time");
addTheme("Trust framing", "trusted, verified, transparent");
showStep(1);
loadSetupStatus();
