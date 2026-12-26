// Read-only queue selector. It never schedules work or touches the site.
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";

export function selectTasks(tasks) {
  if (!Array.isArray(tasks)) throw Error("任务清单应为数组");
  const byId = new Map();
  const states = ["todo", "doing", "done", "blocked", "parked"];
  for (const t of tasks) {
    if (!t.id || byId.has(t.id)) throw Error("编号缺失或重复 " + t.id);
    if (
      !states.includes(t.state) ||
      !Array.isArray(t.deps) ||
      !Array.isArray(t.files) ||
      !t.title ||
      !t.action ||
      !t.accept ||
      !t.track
    )
      throw Error(t.id + " 的状态、依赖或任务说明有误");
    if (["blocked", "parked"].includes(t.state) && !t.reason?.trim())
      throw Error(t.id + " 缺少等待原因");
    if (t.state === "done" && !t.evidence?.trim())
      throw Error(t.id + " 缺少验收记录");
    byId.set(t.id, t);
  }

  const visiting = new Set(),
    checked = new Set();
  function check(id) {
    if (checked.has(id)) return;
    if (visiting.has(id)) throw Error("存在循环依赖 " + id);
    visiting.add(id);
    for (const dep of byId.get(id).deps) {
      if (!byId.has(dep)) throw Error(id + " 引用了不存在的任务 " + dep);
      check(dep);
    }
    checked.add(id);
    visiting.delete(id);
  }
  for (const id of byId.keys()) check(id);
  const available = tasks.filter((t) =>
    t.deps.every((id) => byId.get(id).state === "done"),
  );
  const active = tasks.filter((t) => t.state === "doing");
  if (active.length > 1) throw Error("存在多条进行中的任务，请先核对队列");
  if (active.length && !available.includes(active[0]))
    throw Error("进行中的任务依赖尚未完成");
  const ready = [...active, ...available.filter((t) => t.state === "todo")];
  return { next: ready[0] ?? null, ready: ready.map((t) => t.id) };
}

if (
  process.argv[1] &&
  pathToFileURL(process.argv[1]).href === import.meta.url
) {
  const tasks = JSON.parse(
    await readFile(
      new URL("../docs/maintenance.json", import.meta.url),
      "utf8",
    ),
  );
  const result = selectTasks(tasks);
  const t = result.next;
  if (process.argv.includes("--json"))
    console.log(JSON.stringify(result, null, 2));
  else if (process.argv.includes("--list")) {
    for (const task of tasks) {
      const state =
        task.state === "todo" && !result.ready.includes(task.id)
          ? "等待前置"
          : task.state;
      console.log([task.id, state, task.track, task.title].join("  "));
    }
  } else if (t) {
    console.log(
      [
        t.id + " · " + t.title,
        t.action,
        "验收要求",
        t.accept,
        "相关文件",
        ...t.files,
        "执行约定见 docs/维护计划.md",
      ].join("\n"),
    );
  } else console.log("当前没有可推进的任务。保留等待项和后置项。");
}
