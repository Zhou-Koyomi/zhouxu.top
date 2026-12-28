import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import {
  loadContent,
  validateContent,
  archiveText,
} from "./archive-content.mjs";
import { escapeHtml } from "../src/html.ts";
import { gallery } from "./gallery.mjs";

const content = await loadContent();
test("all published downloads match the shared content, including the UTF-8 BOM", async () => {
  for (const record of content.records) {
    if (record.draft) {
      await assert.rejects(
        readFile(
          new URL(
            `../public/archives/ZHOUXU-${record.id}.txt`,
            import.meta.url,
          ),
        ),
        { code: "ENOENT" },
      );
      continue;
    }
    assert.equal(
      (
        await readFile(
          new URL(
            `../public/archives/ZHOUXU-${record.id}.txt`,
            import.meta.url,
          ),
          "utf8",
        )
      ).replace(/\r\n/g, "\n"),
      archiveText(record),
    );
  }
});

const invalidCases = [
  [
    "blank image description",
    (c) => {
      c.records[8].imageAlt = "  ";
    },
    /imageAlt/,
  ],
  [
    "missing title",
    (c) => {
      delete c.records[0].title;
    },
    /records\[0\].title/,
  ],
  [
    "blank abstract",
    (c) => {
      c.records[0].abstract = "  ";
    },
    /abstract/,
  ],
  [
    "duplicate ID",
    (c) => {
      c.records[1].id = "X-001";
    },
    /重复编号/,
  ],
  [
    "reordered ID",
    (c) => {
      [c.records[0], c.records[1]] = [c.records[1], c.records[0]];
    },
    /X-001/,
  ],
  [
    "unknown category",
    (c) => {
      c.records[0].category = "未知";
    },
    /未知分类/,
  ],
  [
    "empty column",
    (c) => {
      for (const r of c.records)
        if (r.category === c.columns[0]) r.draft = true;
    },
    /至少一份公开档案/,
  ],
  [
    "missing record",
    (c) => {
      c.records.splice(1, 1);
    },
    /X-002/,
  ],
  [
    "null record",
    (c) => {
      c.records[0] = null;
    },
    /必须是档案对象/,
  ],
  [
    "empty findings",
    (c) => {
      c.records[0].findings = [];
    },
    /findings/,
  ],
  [
    "non-text findings",
    (c) => {
      c.records[0].findings = [42];
    },
    /findings/,
  ],
  [
    "unsafe URL",
    (c) => {
      c.records[0].source = "javascript:alert(1)";
    },
    /HTTPS/,
  ],
  [
    "invalid URL",
    (c) => {
      c.records[0].source = "example.com";
    },
    /HTTPS/,
  ],
  [
    "duplicate categories",
    (c) => {
      c.categories[1] = c.categories[0];
    },
    /不能重复/,
  ],
  [
    "reserved category",
    (c) => {
      c.categories[0] = "全部档案";
    },
    /全部档案/,
  ],
  [
    "mismatched columns",
    (c) => {
      c.columns[0] = "其他";
    },
    /相同的五个分类/,
  ],
];
for (const [name, mutate, error] of invalidCases) {
  test(`rejects ${name}`, () => {
    const invalid = structuredClone(content);
    mutate(invalid);
    assert.throws(() => validateContent(invalid), error);
  });
}
test("accepts independent filter and column order", () => {
  const edited = structuredClone(content);
  edited.categories.reverse();
  assert.equal(validateContent(edited), edited);
});
test("plain-text punctuation stays literal in HTML and downloadable text", () => {
  const title = `<玻璃> & "实验" 'A'`;
  const edited = structuredClone(content);
  edited.records[0].title = title;
  validateContent(edited);
  assert.equal(
    escapeHtml(title),
    "&lt;玻璃&gt; &amp; &quot;实验&quot; &#39;A&#39;",
  );
  assert.ok(archiveText(edited.records[0]).includes(title));
});

test("published works and process sheets are available in the lightweight gallery", () => {
  const html = gallery();
  for (const record of content.records) {
    if (record.draft || record.category !== "视觉作品") continue;
    assert.ok(html.includes(`<details id="${record.id}">`), record.id);
    if (record.processStage) {
      assert.ok(html.includes(`href="/works/process/${record.id}-${record.processStage}.webp"`), record.id);
    }
  }
});

test("an additional work keeps its ID and may extend a column", () => {
  const edited = structuredClone(content);
  edited.records.push({
    ...edited.records[8],
    id: "X-" + String(edited.records.length + 1).padStart(3, "0"),
  });
  assert.equal(validateContent(edited), edited);
});
