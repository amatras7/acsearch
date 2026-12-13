const deadline = 3 * 60 * 60 * 1000;

export function monitorUpdates(updatedAt) {
  const banner = document.querySelector("#update-warning");
  const message = banner.querySelector("span");
  banner.querySelector("button").onclick = () => location.reload();
  let latest = Date.parse(updatedAt);
  let checking = false;

  function display() {
    const stale = Date.now() - latest > deadline;
    banner.hidden = !stale && latest <= Date.parse(updatedAt);
    const text = stale ? "文献库已超过 3 小时未更新，近期收录可能不完整。"
      : "已有更新，刷新后可查看最新文献。";
    if (message.textContent !== text) message.textContent = text;
  }

  async function check() {
    if (document.hidden || checking) return;
    checking = true;
    try {
      const response = await fetch("./updated.json", { cache: "no-store", signal: AbortSignal.timeout(8000) });
      if (!response.ok) throw new Error();
      const timestamp = Date.parse((await response.json()).updatedAt);
      if (timestamp > latest) latest = timestamp;
      display();
    } catch {
      if (Date.now() - latest > deadline) {
        message.textContent = "当前页面数据已超过 3 小时，暂时无法核实最新进度。";
        banner.hidden = false;
      }
    } finally {
      checking = false;
    }
  }
  display();
  if (!banner.hidden) check();
  setInterval(check, 60000);
  document.addEventListener("visibilitychange", check);
}
