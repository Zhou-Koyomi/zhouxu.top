import { packAssembly } from "./scripts/pack-assembly.mjs";
import { gallery } from "./scripts/gallery.mjs";
import { defineConfig } from "vite";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { createHash } from "node:crypto";

// Keep Blender's stable source/export paths, while production URLs identify
// exact bytes and can be cached without revalidation across deployments.
const models = ["archive-cassette", "archive-assembly"].map((name) => {
  const source = readFileSync(`public/assets/${name}.glb`);
  const hash = createHash("sha256").update(source).digest("hex").slice(0, 16);
  return {
    key: `assets/${name}.glb`,
    fileName: `assets/${name}.${hash}.glb`,
    source,
  };
});
// Small local previews must be available even if every image request stalls.
const previews = Object.fromEntries(
  ["works/preview", "works"].flatMap((dir) =>
    readdirSync("public/" + dir)
      .filter(
        (file) =>
          /^X-\d+\./.test(file) &&
          file.endsWith(dir === "works" ? ".svg" : ".webp"),
      )
      .map((file) => [
        file.split(".")[0],
        "data:image/" +
          (file.endsWith(".svg") ? "svg+xml" : "webp") +
          ";base64," +
          readFileSync("public/" + dir + "/" + file).toString("base64"),
      ]),
  ),
);
const hasNovecento = ["Normal", "DemiBold", "Bold"].every((weight) =>
  existsSync(
    `public/fonts/novecento/webFonts/NovecentoSansWide${weight}/font.woff2`,
  ),
);
export default defineConfig(async ({ mode, command }) => {
  const source = await packAssembly(models[1].source);
  const hash = createHash("sha256").update(source).digest("hex").slice(0, 16);
  const packed = {
    key: "assets/archive-assembly.glb.gz",
    fileName: `assets/archive-assembly.${hash}.glb.gz`,
    source,
  };
  const assets = [...models, packed];
  return {
    base: mode === "wallpaper" ? "./" : "/",
    define: {
      __WORK_PREVIEWS__: JSON.stringify(previews),
      __RHINE_MODELS__: JSON.stringify(
        Object.fromEntries(assets.map((model) => [model.key, model.fileName])),
      ),
      __RHINE_NOVECENTO__: JSON.stringify(hasNovecento),
    },
    plugins: [
      {
        name: "standalone-gallery",
        transformIndexHtml: {
          order: "post",
          handler(html) {
            if (mode === "wallpaper") return html;
            if (command === "build")
              html = html.replace(
                "/assets/archive-assembly.glb.gz",
                "/" + packed.fileName,
              );
            const strip = ["X-009", "X-014", "X-016"]
              .filter((id) => previews[id])
              .map(
                (id) =>
                  `<img src="${previews[id]}" alt="" style="width:min(25vw,104px);height:min(32vw,136px);object-fit:cover">`,
              )
              .join("");
            // In a serialized connection render the entry link and first images
            // before the much larger model transfer, without delaying JS execution.
            const css = html.match(/<link rel="stylesheet"[^>]*>/g) ?? [];
            for (const tag of css) html = html.replace(tag, "");
            return html
              .replace("<!-- artwork-strip -->", strip)
              .replace(
                '<link rel="preload"',
                css.join("") + '<link rel="preload"',
              );
          },
        },
        configureServer(server) {
          server.middlewares.use("/gallery/", (_req, res) => {
            res.setHeader("Content-Type", "text/html;charset=utf-8");
            res.end(gallery());
          });
        },
        generateBundle() {
          if (mode !== "wallpaper")
            this.emitFile({
              type: "asset",
              fileName: "gallery/index.html",
              source: gallery(),
            });
        },
      },
      {
        name: "versioned-model-assets",
        apply: "build",
        buildStart() {
          this.emitFile({
            type: "asset",
            fileName: "licenses/meshoptimizer.txt",
            source: readFileSync("node_modules/meshoptimizer/LICENSE.md"),
          });
          for (const model of assets)
            this.emitFile({
              type: "asset",
              fileName: model.fileName,
              source: model.source,
            });
        },
      },
      ...(mode === "wallpaper"
        ? [
            {
              name: "wallpaper-host",
              transformIndexHtml(html: string) {
                return {
                  html: html.replace(/\s*<link rel="manifest"[^>]*>/, ""),
                  tags: [
                    {
                      tag: "script",
                      children: readFileSync("wallpaper/host.js", "utf8"),
                      injectTo: "head-prepend" as const,
                    },
                  ],
                };
              },
            },
          ]
        : []),
    ],
  };
});
