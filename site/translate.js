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

lookup.addEventListener("click", async () => {
  const text = term.textContent;
  if (new TextEncoder().encode(text).length > 500) {
    result.textContent = "选中的文字太长，请缩短到一个词或短语。";
    return;
  }
  const request = ++revision;
  result.textContent = "查询中…";
  try {
    const query = new URLSearchParams({ q: text, langpair: "en|zh-CN" });
    const response = await fetch("https://api.mymemory.translated.net/get?" + query, {
      credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) throw new Error();
    const data = await response.json();
    const translated = data.responseData?.translatedText;
    if (Number(data.responseStatus) !== 200 || !translated) throw new Error();
    if (revision === request) result.textContent = translated + " · MyMemory";
  } catch {
    if (revision === request) result.textContent = "翻译服务暂时不可用，请稍后重试。";
  }
});
