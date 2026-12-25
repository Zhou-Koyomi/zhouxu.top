type EntryOptions = {
  root: HTMLElement;
  unlock: () => Promise<boolean>;
  cancel: () => void;
  quick: boolean;
  start: (silent: boolean, quick: boolean) => void;
};

/** Owns the entry gesture, including keyboard focus and failed audio startup. */
export class StartupGate {
  private state: "loading" | "waiting" | "starting" | "error" | "started" = "loading";
  private request = 0;
  private button: HTMLButtonElement;
  private quick: HTMLButtonElement;
  private silent: HTMLButtonElement;
  private status: HTMLElement;
  constructor(private options: EntryOptions) {
    const { root } = options;
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-modal", "true");
    root.setAttribute("aria-label", "进入 ZHOUXU.TOP 档案终端");
    root.insertAdjacentHTML("beforeend", '<div class="entry-controls"><button class="entry-start" disabled>正在准备终端…</button><button class="entry-quick" disabled>快速进入 · 跳过动画 ↗</button><button class="entry-silent" hidden>关闭声音并进入</button><p class="entry-status" role="status">资源就绪后即可进入</p></div>');
    this.button = root.querySelector<HTMLButtonElement>(".entry-start")!;
    this.quick = root.querySelector<HTMLButtonElement>(".entry-quick")!;
    this.silent = root.querySelector<HTMLButtonElement>(".entry-silent")!;
    this.status = root.querySelector<HTMLElement>(".entry-status")!;
    root.addEventListener("click", event => {
      event.stopPropagation();
      if ((event.target as Element).closest("a")) return;
      if ((event.target as Element).closest(".entry-silent")) {
        this.request++;
        options.cancel();
        this.finish(true);
      } else if (this.state === "waiting" || this.state === "error") {
        if ((event.target as Element).closest("button")) options.quick = !!(event.target as Element).closest(".entry-quick");
        this.enter();
      }
    });
    root.addEventListener("keydown", event => {
      event.stopPropagation();
      if (event.key === "Tab") {
        const buttons = [...root.querySelectorAll<HTMLElement>("button:enabled:not([hidden]), a[href]")];
        if (!buttons.length) { event.preventDefault(); return; }
        const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
        event.preventDefault();
        buttons[(index + (event.shiftKey ? buttons.length - 1 : 1)) % buttons.length].focus();
      }
      // Let native buttons activate on Enter/Space, and never leak this event
      // to the terminal's Enter-to-skip handler.
    });
  }
  get phase() { return this.state; }
  ready() {
    this.state = "waiting";
    this.options.root.dataset.entry = "waiting";
    this.button.disabled = false;
    this.quick.disabled = false;
    this.button.textContent = "完整启动 →";
    this.options.root.querySelector(":scope > span")!.textContent = "PERSONAL ARCHIVE / READY";
    this.status.textContent = "按 Enter 使用所选方式 · 自动记住选择";
    (this.options.quick ? this.quick : this.button).focus({ preventScroll: true });
  }
  private enter() {
    ++this.request;
    this.state = "starting";
    this.options.root.dataset.entry = "starting";
    this.button.setAttribute("aria-disabled", "true");
    this.button.textContent = "正在进入…";
    this.status.textContent = "声音将在载入完成后自动开始";
    // Resume the audio context inside this click, but never hold navigation
    // for network buffers or decoding. Sound stays best-effort.
    void this.options.unlock().catch(() => {});
    this.finish(false);
  }
  private finish(silent: boolean) {
    if (this.state === "started") return;
    this.state = "started";
    this.options.start(silent, this.options.quick);
  }
}
