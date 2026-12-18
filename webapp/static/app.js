"use strict";

const byId = id => document.getElementById(id);
const t = (sr, en) => root.lang === "en" ? en : sr;
const form = byId("job");
const fields = form.elements;
const result = byId("result");
const dialog = document.querySelector("dialog");
const formats = {
  convert: ["xlsx", "xlsm", "xls", "ods", "csv", "tsv"],
  validate: ["xhtml", "html", "htm"],
};
let page = "convert";
let file = null;
let busy = false;
let lastResult = null;

function node(tag, text, className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}

function message(text, bad = false) {
  result.hidden = false;
  result.classList.toggle("bad", bad);
  result.replaceChildren(node("h2", text));
}

function fileInfo() {
  const extensions = formats[page];
  if (!extensions) return;
  byId("file").accept = extensions.map(value => "." + value).join(",");
  byId("filename").textContent = file?.name || t("Prevuci fajl ovde", "Drop your file here");
  byId("formats").textContent = file
    ? Math.ceil(file.size / 1024) + " KB"
    : extensions.join(" · ").toUpperCase() + " · 25 MB";
}

function resetResults() {
  lastResult = null;
  result.hidden = true;
}

function selectFile(candidate) {
  if (!candidate || busy) return;
  resetResults();
  file = null;
  if (!formats[page].includes(candidate.name.split(".").pop().toLowerCase())) {
    message(t("Format nije podržan.", "Unsupported file format."), true);
  } else if (!candidate.size || candidate.size > 25 * 1024 * 1024) {
    message(t("Fajl je prazan ili veći od 25 MB.", "Empty file or larger than 25 MB."), true);
  } else {
    file = candidate;
  }
  fileInfo();
}

function updateMethod() {
  const method = fields.validate_mode;
  method.options[1].textContent = t("Samo struktura · XML", "Structure only · XML");
  method.options[2].textContent = t("Bez provere", "Skip validation");
  method.options[2].disabled = page === "validate";
  if (method.options[2].disabled && method.value === "none") method.value = "arelle";
  const standard = ["us-gaap", "hmrc"].includes(fields.taxonomy.value);
  byId("hint").textContent = {
    arelle: standard ? t("Potrebni su internet i koncepti izabranog profila.", "Requires internet and matching concepts.")
      : t("Prva provera preuzima IFRS šeme.", "The first check downloads IFRS schemas."),
    structural: t("Provera XML strukture bez taksonomije.", "XML structure without taxonomy checks."),
    none: t("Izveštaj će ostati neproveren.", "Your report will be unvalidated."),
  }[method.value];
}

function switchPage(name) {
  if (busy) return;
  if (page !== name) {
    file = null;
    resetResults();
  }
  page = document.body.dataset.page = name;
  for (const button of document.querySelectorAll("[data-page]")) {
    if (button.tagName === "BUTTON") {
      button.setAttribute("aria-current", button.dataset.page === page ? "page" : "false");
    }
  }
  byId("task").hidden = !formats[page];
  byId("docs").hidden = page !== "docs";
  byId("examples").hidden = page !== "examples";
  for (const field of form.querySelectorAll(".convert input")) field.disabled = page === "validate";
  fileInfo();
  updateMethod();
}

function showResult(data) {
  lastResult = data;
  const validation = page === "convert" ? data.validation : data;
  const ok = data.success ?? data.valid;
  const title = ok
    ? (page === "convert" ? t("Izveštaj je kreiran", "Report created") : t("Provera je uspešna", "Validation passed"))
    : (data.xhtml_url ? t("Izveštaj zahteva ispravke", "Report needs corrections") : t("Obrada nije uspela", "Processing failed"));
  message(title, !ok);
  if (data.facts_count) {
    result.append(node("p", [
      data.facts_count + t(" stavki", " facts"),
      data.contexts_count + t(" konteksta", " contexts"),
      data.units_count + t(" jedinica", " units"),
    ].join("  ·  ")));
  }
  if (validation?.method) {
    const method = validation.method === "arelle" ? "Arelle" : "XML";
    result.append(node("p", method + (validation.valid ? t(" · Provera uspešna", " · Passed") : t(" · Provera nije uspela", " · Failed"))));
  } else if (data.xhtml_url) {
    result.append(node("p", t("Bez validacije", "Not validated"), "warnings"));
  }
  for (const key of ["errors", "warnings", "info"]) {
    const lines = new Set([...(data[key] || []), ...(validation?.[key] || [])]);
    if (data.error && key === "errors") lines.add(data.error);
    if (!lines.size) continue;
    const list = node("ul", "", key);
    for (const line of lines) list.append(node("li", line));
    result.append(list);
  }
  if (!data.xhtml_url) return;
  const buttons = node("div", "", "actions");
  for (const [format, url] of [["XHTML", data.xhtml_url], ["ZIP", data.zip_url]]) {
    if (!url) continue;
    const link = node("a", t("Preuzmi ", "Download ") + format);
    link.href = url;
    link.download = "";
    buttons.append(link);
  }
  const preview = node("button", t("Pregled", "Preview"));
  preview.onclick = () => {
    dialog.querySelector("iframe").src = "/preview/" + data.job_id;
    dialog.showModal();
  };
  buttons.append(preview);
  result.append(buttons, node("p", t("Preuzimanje je dostupno jedan sat.", "Downloads expire in one hour."), "hint"));
}

async function loadSample(name) {
  if (busy) return;
  switchPage("convert");
  form.reset();
  updateMethod();
  try {
    const response = await fetch("/examples/" + encodeURIComponent(name));
    if (!response.ok) throw new Error();
    const blob = await response.blob();
    if (page === "convert") selectFile(new File([blob], name));
  } catch {
    message(t("Primer nije dostupan.", "Example unavailable."), true);
  }
}

form.onsubmit = async event => {
  event.preventDefault();
  if (busy) return;
  if (!file) {
    message(t("Prvo izaberi dokument.", "Select a file first."), true);
    byId("drop").focus();
    return;
  }
  const payload = new FormData(form);
  payload.set(page === "convert" ? "excel_file" : "xhtml_file", file);
  payload.set("package", fields.package.checked);
  payload.set("validate", fields.validate_mode.value !== "none");
  if (fields.validate_mode.value === "none") payload.set("validate_mode", "structural");
  busy = true;
  lastResult = null;
  const controls = document.querySelectorAll("button:not(#theme):enabled, input:enabled, select:enabled");
  for (const control of controls) control.disabled = true;
  message(t("Obrada dokumenta je u toku…", "Processing document…"));
  result.scrollIntoView({block: "nearest"});
  try {
    const response = await fetch("/" + page, {method: "POST", body: payload});
    showResult(await response.json());
  } catch {
    message(t("Obrada je prekinuta. Proveri lokalni server i pokušaj ponovo.", "Processing interrupted. Check the local server and try again."), true);
  } finally {
    busy = false;
    for (const control of controls) control.disabled = false;
    result.focus();
  }
};

for (const button of document.querySelectorAll("nav button")) button.onclick = () => switchPage(button.dataset.page);
for (const button of document.querySelectorAll("[data-sample]")) button.onclick = () => loadSample(button.dataset.sample);
byId("sample").onclick = () => loadSample("bilans_2025.xlsx");
byId("drop").onclick = () => byId("file").click();
byId("file").onchange = event => {
  selectFile(event.target.files[0]);
  event.target.value = "";
};
document.ondragover = event => event.preventDefault();
document.ondrop = event => event.preventDefault();
byId("drop").ondragover = () => byId("drop").classList.add("over");
byId("drop").ondragleave = () => byId("drop").classList.remove("over");
byId("drop").ondrop = event => {
  byId("drop").classList.remove("over");
  selectFile(event.dataTransfer.files[0]);
};
form.oninput = event => {
  if (event.target !== byId("file")) resetResults();
  updateMethod();
};
byId("theme").onclick = () => {
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem("theme", root.dataset.theme);
};
byId("language").onclick = () => {
  root.lang = t("en", "sr-Latn");
  localStorage.setItem("language", root.lang);
  byId("language").textContent = t("EN", "SR");
  fileInfo();
  updateMethod();
  if (lastResult) showResult(lastResult);
};
byId("close").onclick = () => dialog.close();
dialog.onclose = () => dialog.querySelector("iframe").removeAttribute("src");
byId("language").textContent = t("EN", "SR");
switchPage(location.pathname === "/docs" ? "docs" : "convert");
fetch("/health").then(response => response.json()).then(data => {
  if (!data.arelle) throw new Error();
  byId("engine").textContent = "Arelle " + data.arelle;
  byId("engine").parentElement.classList.add("ok");
}).catch(() => {
  byId("engine").textContent = t("Arelle nije dostupan", "Arelle unavailable");
  byId("engine").parentElement.classList.add("bad");
});
