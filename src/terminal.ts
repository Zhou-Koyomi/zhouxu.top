import type { ArchiveRecord } from "./data";

export function createTerminal(
  files: ArchiveRecord[],
  open: (r: ArchiveRecord) => void,
  theme: () => void,
) {
  const panel = document.createElement("dialog");
  panel.className = "zx-terminal";
  panel.setAttribute("aria-label", "档案命令行");
  panel.innerHTML = `<form><header>ZX / ARCHIVE SHELL <button type="button">ESC ×</button></header>
    <pre role="log"></pre><label>› <input autofocus autocomplete="off" spellcheck="false" aria-label="命令" placeholder="open X-016"></label></form>`;
  document.body.append(panel);
  const input = panel.querySelector("input")!;
  const log = panel.querySelector("pre")!;
  const help =
    "about · now · works · projects · notes · collection · contact\nopen X-016 · random · theme · clear · help · exit";
  log.textContent = help;
  panel.querySelector("button")!.onclick = () => panel.close();
  panel.onkeydown = (e) => e.stopPropagation();
  panel.onwheel = (e) => e.stopPropagation();
  panel.querySelector("form")!.onsubmit = (e) => {
    e.preventDefault();
    const line = input.value.trim().toLowerCase();
    input.value = "";
    if (!line) return;
    if (line === "clear") {
      log.textContent = "";
      return;
    }
    if (line === "exit") return panel.close();
    const commands = new Map([
      ["about", "X-001"],
      ["now", "X-004"],
      ["contact", "X-025"],
      ["works", "视觉作品"],
      ["projects", "工程项目"],
      ["notes", "研究笔记"],
      ["collection", "私人收藏"],
    ]);
    const key =
      commands.get(line) ?? line.match(/^open\s+(x-\d+)$/)?.[1].toUpperCase();
    const target =
      line === "random"
        ? files[Math.floor(Math.random() * files.length)]
        : files.find((r) => r.id === key);
    if (target) {
      panel.close();
      open(target);
      return;
    }
    const list = files
      .filter((r) => r.category === key)
      .map((r) => r.id + "  " + r.title);
    if (line === "theme") theme();
    const result =
      line === "help"
        ? help
        : line === "theme"
          ? "主题已切换"
          : list.join("\n") || "未找到命令或档案，输入 help 查看用法。";
    log.textContent = (log.textContent + "\n› " + line + "\n" + result).slice(
      -6000,
    );
    log.scrollTop = log.scrollHeight;
  };
  return panel;
}
