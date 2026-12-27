# ZHOUXU.TOP · HOME OS

ZhouXu 的个人主页 —— 一座可以漫游的三维档案终端。

**[进入三维档案库](https://zhouxu.top/) · [直接看作品](https://zhouxu.top/gallery/)**

想先看画，可以在启动页右上角点「直接看作品」。轻量画廊独立打开，无需加载三维模型。展开一幅画，就能阅读简介、查看细节和打开原图。

在三维档案库里，打开「关于本站」也能进入画廊。从某幅作品的详情页点「轻量画廊」，会直接展开这幅作品。

## 栏目

| 栏目 | 内容 |
| --- | --- |
| 视觉作品 | 绘画、画面细节与原图，如[《百叶窗》](https://zhouxu.top/gallery/#X-011) |
| 工程项目 | 个人网站、XiaoQ-Companion、MathAnalysisAI.Server 等项目 |
| 个人档案 | 关于我、使用指南、正在进行的事与联系方式 |
| 研究笔记 | 开发中遇到的问题和解决过程，如切换画作时怎样避免显示旧图 |
| 私人收藏 | 收藏的物件和相关记录，如「屏幕里的仪表」 |

## 操作方式

- `←` `→` 切换栏目，`↑` `↓` 选择档案，`Enter` 读取
- `/` 打开档案检索，`Esc` 返回
- 在档案架上按反引号键打开命令行，输入 `help` 查看命令
- 档案详情页支持 360° 查看文档模型、导出对应 txt 文件、收藏档案

## 本地开发

```bash
npm install
npm run dev      # 本地预览
npm run build    # 构建到 dist/
```

## 更新网站内容

所有档案文案集中在 [`content/archives.json`](content/archives.json)。操作步骤见[内容维护说明](content/README.md)和[更新计划](docs/维护计划.md)。

- `records` 按编号连续排列。保持已发布编号稳定，`draft: true` 的条目不参与公开导航。草稿仍在仓库中，请勿放入私密信息。
- `categories` 决定检索顺序，`columns` 决定档案架上五栏的顺序。每栏至少一份公开档案，导航同时显示最多八个刻度，超过八份仍能循环浏览。
- 构建时会校验数据并重新生成轻量画廊和 `public/archives/` 中的 TXT 下载。

## 作品图片

新增或替换图片后运行 `python scripts/prepare-works.py` 生成三档 WebP。三维档案先显示内嵌预览，再在后台加载当前作品的清晰图。切换时会取消旧请求，下载失败时保留预览。轻量画廊在页面中嵌入缩略图，展开作品后才请求清晰图。原图可单独打开或下载。

## 部署

静态站点，构建产物为 `dist/`。当前通过 Cloudflare Pages 自动部署：推送到 `main` 分支即触发重新构建。

- Build command: `npm run build`
- Output directory: `dist`

## 技术

Three.js · TypeScript · Vite · MiSans 字体

## 致谢与许可

本站基于 [RhineLabUI](https://github.com/LBEILC/RhineLabUI) 改造（MIT License），感谢原作者开源。原项目的署名与许可文件保留于仓库中。
