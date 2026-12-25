import fs from "node:fs/promises";
import { loadContent, archiveText } from "./archive-content.mjs";

// Validate the entire input before writing any downloads.
const { records } = await loadContent();
const output = new URL("../public/archives/", import.meta.url);
await fs.mkdir(output, { recursive: true });
for (const record of records) {
  if (record.draft) {
    await fs.rm(new URL(`ZHOUXU-${record.id}.txt`, output), { force: true });
    continue;
  }
  await fs.writeFile(
    new URL(`ZHOUXU-${record.id}.txt`, output),
    archiveText(record),
    "utf8",
  );
}
console.log(
  `Prepared ${records.filter((r) => !r.draft).length} downloadable archive records.`,
);
