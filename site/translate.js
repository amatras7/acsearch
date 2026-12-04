import { revisedTitles, refineTerms } from "./academic-titles.js";

const panel = document.querySelector("#translation");
const lookup = document.querySelector("#translate-selection");
const term = document.querySelector("#translation-term");
const result = document.querySelector("#translation-result");
let revision = 0;

function close() {
  revision++;
  panel.hidden = true;
}

function selectedEnglish() {
  const selection = window.getSelection();
  if (!selection?.rangeCount || selection.isCollapsed) return "";
  const node = selection.getRangeAt(0).commonAncestorContainer;
  const element = node.nodeType === Node.TEXT_NODE ? node.parentElement : node;
  if (!element.closest?.(".row-title, #paper-title")) return "";
  const text = selection.toString().trim();
  return /[a-z]/i.test(text) ? text : "";
}

document.addEventListener("selectionchange", () => {
  const text = selectedEnglish();
  if (!text || (!panel.hidden && text === term.textContent)) return;
  revision++;
  term.textContent = text;
  document.querySelector("#youdao-word").href = "https://www.youdao.com/result?lang=en&word=" + encodeURIComponent(text);
  result.textContent = "";
  panel.hidden = false;
});
// Dragging or long-pressing a list title should keep the selected text in place.
document.querySelector("#results").addEventListener("click", event => {
  if (selectedEnglish() && event.target.closest(".row-title")) event.stopImmediatePropagation();
}, true);
document.addEventListener("pointerdown", event => {
  if (!panel.contains(event.target)) close();
});
document.querySelector("#close-translation").addEventListener("click", close);
document.addEventListener("keydown", event => {
  if (event.key === "Escape") close();
});

async function translateText(text, title = false) {
  try {
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    const response = await fetch("https://cxserver.wikimedia.org/v2/translate/en/zh/MinT", {
      method: "POST", body: new URLSearchParams({ html: paragraph.outerHTML }),
      credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) throw new Error();
    const { contents } = await response.json();
    if (typeof contents !== "string") throw new Error();
    const template = document.createElement("template");
    template.innerHTML = contents;
    const translated = template.content.textContent.trim();
    if (translated) return translated;
  } catch {
    // Try the secondary provider when MinT is unavailable.
  }
  if (title) return translateFallbackTitle(text);
  return fallbackText(text);
}

async function fallbackText(text) {
  const query = new URLSearchParams({ q: text, langpair: "en|zh-CN" });
  const response = await fetch("https://api.mymemory.translated.net/get?" + query, {
    credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new Error();
  const data = await response.json();
  if (Number(data.responseStatus) !== 200 || !data.responseData?.translatedText) throw new Error();
  return data.responseData.translatedText;
}

const toggle = document.querySelector("#translate-title");
const heading = document.querySelector("#paper-title");
const titleStatus = document.querySelector("#title-translation-status");
const cache = new Map();
let original = "";
let publishedTranslation = "";
let enabled = false;
try { enabled = localStorage.getItem("acsearch:translate-titles") === "true"; } catch {}

async function translateFallbackTitle(title) {
  const chunks = [];
  let chunk = "";
  const encoder = new TextEncoder();
  for (const word of title.split(/\s+/)) {
    if (chunk && encoder.encode(chunk + " " + word).length > 500) {
      chunks.push(chunk);
      chunk = "";
    }
    chunk += (chunk ? " " : "") + word;
  }
  chunks.push(chunk);
  const parts = [];
  for (const part of chunks) parts.push(await fallbackText(part));
  return parts.join(" ");
}

export async function showTitle(title, titleZh = "") {
  original = title;
  publishedTranslation = titleZh;
  toggle.setAttribute("aria-pressed", String(enabled));
  toggle.textContent = enabled ? "关闭翻译" : "翻译标题";
  heading.textContent = title;
  heading.lang = "en";
  titleStatus.textContent = "";
  if (!enabled || !title) return;
  const revised = revisedTitles.get(title);
  if (revised || titleZh) {
    heading.textContent = revised || refineTerms(title, titleZh);
    heading.lang = "zh-CN";
    titleStatus.textContent = revised ? "修订译名" : "有道翻译";
    return;
  }
  titleStatus.textContent = "正在翻译…";
  if (!cache.has(title)) cache.set(title, translateText(title, true).catch(error => {
    cache.delete(title);
    throw error;
  }));
  try {
    const chinese = await cache.get(title);
    if (!enabled || original !== title || publishedTranslation) return;
    heading.textContent = refineTerms(title, chinese);
    heading.lang = "zh-CN";
    titleStatus.textContent = "";
  } catch {
    if (enabled && original === title) titleStatus.textContent = "暂时无法翻译，已显示原文。";
  }
}

toggle.addEventListener("click", () => {
  enabled = !enabled;
  try { localStorage.setItem("acsearch:translate-titles", String(enabled)); } catch {}
  showTitle(original, publishedTranslation);
});

lookup.addEventListener("click", async () => {
  const text = term.textContent;
  if (new TextEncoder().encode(text).length > 500) {
    result.textContent = "选中的文字太长，请缩短到一个词或短语。";
    return;
  }
  const request = ++revision;
  result.textContent = "查询中…";
  try {
    const translated = await translateText(text);
    if (revision === request) result.textContent = translated;
  } catch {
    if (revision === request) result.textContent = "翻译服务暂时不可用，请稍后重试。";
  }
});
