// 带配图的档案（视觉作品与工程项目）的 360° 预览配置。命中的档案在模型
// 查看器中以画框展板替代光学环组/光学核心；其余档案保持装配模型原行为。
import { records } from "./data";
export interface ArtworkPartLabel {
  label: string;
  en: string;
}
export interface ArtworkInfo {
  /** 运行时图片 URL（public/works 下）。 */
  src: string;
  /** 作品标题，用于盖板标签与贴图降级占位。 */
  title: string;
  /** 图片自然尺寸，用于展板宽高比与纹理加载失败时的兜底。 */
  width: number;
  height: number;
  /** 装配结构列表中被替换部件的显示文案。 */
  partLabels: {
    "optical-lenses": ArtworkPartLabel;
    "optical-core": ArtworkPartLabel;
    substrate: ArtworkPartLabel;
  };
}

const ARTWORK_PART_LABELS: ArtworkInfo["partLabels"] = {
  "optical-lenses": { label: "琥珀画框", en: "AMBER FRAME" },
  "optical-core": { label: "展板画芯", en: "ART PRINT" },
  substrate: { label: "象牙背板", en: "IVORY BACKING" },
};

const projectLabels = {
  "optical-lenses": { label: "金属边框", en: "RAIL" },
  "optical-core": { label: "项目图版", en: "PROJECT ART" },
  substrate: { label: "技术索引", en: "TECH INDEX" },
};

export const ARTWORKS: Record<string, ArtworkInfo> = {
  "X-002": {
    src: "/works/X-002.png",
    title: "我的画像",
    width: 2048,
    height: 2048,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-009": {
    src: "/works/X-009.jpg",
    title: "覆布雕像",
    width: 1015,
    height: 1395,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-010": {
    src: "/works/X-010.png",
    title: "夕",
    width: 1280,
    height: 1710,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-011": {
    src: "/works/X-011.jpg",
    title: "百叶窗",
    width: 1080,
    height: 1303,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-012": {
    src: "/works/X-012.jpg",
    title: "注视",
    width: 1280,
    height: 731,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-013": {
    src: "/works/X-013.jpg",
    title: "兔兔",
    width: 1587,
    height: 2000,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-014": {
    src: "/works/X-014.jpg",
    title: "设计、宇宙和机械",
    width: 1036,
    height: 1552,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-015": {
    src: "/works/X-015.jpg",
    title: "小红",
    width: 1080,
    height: 1080,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-016": {
    src: "/works/X-016.png",
    title: "电子初音",
    width: 1280,
    height: 1890,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-041": {
    src: "/works/X-041.jpg",
    title: "有我呢",
    width: 1080,
    height: 1794,
    partLabels: ARTWORK_PART_LABELS,
  },
  "X-017": {
    src: "/works/X-017.png",
    title: "个人网站",
    width: 1536,
    height: 1024,
    partLabels: projectLabels,
  },
  "X-020": {
    src: "/works/X-020.png",
    title: "MathAnalysisAI.Server",
    width: 1536,
    height: 1024,
    partLabels: projectLabels,
  },
  "X-018": {
    src: "/works/X-018.png",
    title: "Zhou-Koyomi",
    width: 1995,
    height: 772,
    partLabels: projectLabels,
  },
  "X-019": {
    src: "/works/X-019.png",
    title: "XiaoQ-Companion",
    width: 1834,
    height: 1369,
    partLabels: projectLabels,
  },
};

declare const __WORK_PREVIEWS__: Record<string, string>;
export function workPreview(id:string) { return __WORK_PREVIEWS__[id] ?? workImage(id,"thumb"); }

export function workImage(id: string, tier: "display" | "thumb") {
  const original = ARTWORKS[id].src;
  return original.endsWith(".svg") ? original : `/works/${tier}/${id}.webp`;
}

// Optional source sheets belong in src/process/X-016-sketch.png etc.
// Vite emits URLs only. The viewer fetches sheets on demand.
const sheets = import.meta.glob<string>("./process/*.{png,jpg,webp}", {
  eager: true,
  query: "?url",
  import: "default",
});
export function processSheets(id: string) {
  const find = (name: string) =>
    Object.entries(sheets).find(([path]) =>
      path.startsWith("./process/" + id + "-" + name + "."),
    )?.[1];
  const stage = records.find(r => r.id === id)?.processStage;
  const sheet = stage ? `/works/process/${id}-${stage}.webp` : undefined;
  return {
    sketch: stage === "shading" ? sheet : find("sketch"),
    sketchLabel: stage === "shading" ? "排线稿" : "草稿",
    ink: stage === "ink" ? sheet : find("ink"),
  };
}

export function viewerLabels(id: string) {
  const labels = ARTWORKS[id]?.partLabels;
  if (!labels) return;
  const { sketch, ink, sketchLabel } = processSheets(id);
  if (!sketch && !ink) return labels;
  const substrate = ink
    ? { label: sketch ? "创作过程" : "线稿", en: sketch ? "PROCESS" : "LINE ART" }
    : { label: sketchLabel, en: sketchLabel === "排线稿" ? "SHADING" : "SKETCH" };
  return { ...labels, substrate };
}
