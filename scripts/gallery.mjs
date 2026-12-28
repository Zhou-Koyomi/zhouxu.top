import { existsSync, readFileSync, readdirSync } from "node:fs";

const escape = (text) =>
  text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");

// A self-contained route for slow connections, with no runtime or web fonts.
export function gallery() {
  const { records } = JSON.parse(readFileSync("content/archives.json", "utf8"));
  const works = records.filter((r) => !r.draft && r.category === "视觉作品");
  const originals = readdirSync("public/works");
  const cards = works.map((r) => {
    const sheet = r.processStage ? `/works/process/${r.id}-${r.processStage}.webp` : "";
    if (sheet && !existsSync("public" + sheet)) throw Error("缺少过程稿 " + sheet);
    const file = originals.find(
      (f) => f.startsWith(r.id + ".") && /\.(png|webp|jpg|jpeg)$/i.test(f),
    );
    const image = file
      ? readFileSync("public/works/thumb/" + r.id + ".webp").toString("base64")
      : "";
    return `<details id="${r.id}">
      <summary>
        ${image ? `<img alt="${escape(r.imageAlt ?? r.title)}" src="data:image/webp;base64,${image}" data-display="/works/display/${r.id}.webp">` : ""}
        <span><small>${r.id}</small> ${escape(r.title)}</span>
      </summary>
      <section><small>${escape(r.en)} · ${escape(r.date)}</small>
        <p>${escape(r.abstract)}</p>
        ${r.findings.map((t) => "<p>" + escape(t) + "</p>").join("")}
        ${sheet ? `<a class="process-link" href="${sheet}">查看${r.processStage === "ink" ? "线稿" : "排线稿"} ↗</a>` : ""}
        ${file ? `<a href="/works/${encodeURIComponent(file)}">查看原图 ↗</a>` : ""}
      </section></details>`;
  });
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>视觉作品 · ZHOUXU.TOP</title><link rel="icon" href="data:,">
<style>
*{box-sizing:border-box}body{max-width:1130px;margin:auto;background:#f3f2ee;color:#212522;font:16px/1.75 system-ui,sans-serif;padding:26px 5vw 70px}
header,summary span{display:flex;align-items:center;gap:16px}header{justify-content:space-between;border-bottom:1px solid;padding-bottom:14px;font-weight:650}
header b:before{content:"";display:inline-block;width:10px;height:10px;background:#ea791d;margin-right:9px}
a{color:inherit;text-underline-offset:5px}h1{margin:32px 0 22px;line-height:1.2;font-weight:600}
small,header{font:13px/1.6 ui-monospace,monospace;letter-spacing:.06em}small{color:#65655e}
main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:28px;align-items:start}
summary{display:block;cursor:zoom-in}summary::-webkit-details-marker{display:none}summary span{font-weight:600;padding:10px 0;border-bottom:1px solid #b4b4ab}
summary span:after{content:"＋";margin-left:auto}details[open] summary span:after{content:"−"}img{display:block;width:100%;height:clamp(220px,32vw,370px);object-fit:contain;background:#e7e6e0;padding:12px}
details[open]{grid-column:1/-1;scroll-margin-top:18px}details[open] summary{cursor:zoom-out}details[open] img{height:68vh;height:68svh}
section{max-width:680px;margin:18px auto 40px}p{margin:.8em 0}
.process-link{margin-right:1.5em}
@media(max-width:600px){main{grid-template-columns:1fr;gap:20px}img{height:38vh}header{font-size:12px}}
</style></head><body><header><b>ZHOUXU.TOP</b><a href="/">进入三维档案库 ↗</a></header>
<h1>视觉作品 <small> / ${String(works.length).padStart(2, "0")}</small></h1>
<main>${cards.join("")}</main>
<script>
for(const card of document.querySelectorAll("details")) card.ontoggle=()=>{
  if(!card.open)return;
  card.scrollIntoView({block:"start"});
  const img=card.querySelector("img");
  if(!img?.dataset.display)return;
  const next=new Image();
  next.onload=()=>{img.src=next.src;delete img.dataset.display};
  next.src=img.dataset.display;
};
const active=document.getElementById(location.hash.slice(1));
if(active instanceof HTMLDetailsElement)active.open=true;
</script></body></html>`;
}
