# 修改档案内容

[`archives.json`](archives.json) 是页面与 TXT 下载共用的档案数据。修改内容无需编辑 TypeScript；`src/data.ts` 只保留类型和阵列位置映射。

## 文件结构

- `categories`：检索筛选器的五个分类，按显示顺序排列。“全部档案”由界面添加，无需填写。
- `columns`：三维阵列从左到右的五个分类。与 `categories` 包含相同名称，顺序可以不同。
- `records`：从 X-001 连续编号，五个分类各至少一份公开档案。同类按数组顺序展示，导航刻度最多显示八个，方向键可循环浏览整列。

| 字段                        | 内容                                                        |
| --------------------------- | ----------------------------------------------------------- |
| `id`                        | 稳定编号，用于收藏、定位和下载文件名                        |
| `title`、`en`               | 中文标题、英文标题                                          |
| `department`、`category`    | 科室、所属分类；分类须与上面的名称完全一致                  |
| `date`、`lead`、`clearance` | 编目范围、相关人物、访问范围；`RESTRICTED` 对应目录访问状态 |
| `abstract`                  | 摘要                                                        |
| `findings`                  | 至少一条研究记录，使用字符串数组                            |
| `source`                    | 相关资料的完整 HTTP 或 HTTPS 链接                           |

以上字段均必填，文本不能只包含空白。所有内容按纯文本显示，不支持 Markdown 或 HTML；引号按 JSON 规则写为 `\"`，换行写为 `\n`。页面会转义 HTML 特殊字符，TXT 下载保留原文。保留公开设定的来源，区分档案式改写与游戏原文。

带图档案可另填 `imageAlt`，用一句话说明画面中可见的主体和动作。轻量画廊的图片、360° 入口与查看器的读屏描述、TXT 中的图像描述共用这一字段。

## 修改与验证

1. 编辑 JSON 中对应档案的字段。修改分类名称时，同时更新 `categories`、`columns` 和各档案的 `category`。
2. 执行 `npm run export:archives`，校验数据并更新 `public/archives/` 中的下载文件。校验失败时不会写入任何下载文件。
3. 执行 `npm run check:content` 检查校验规则与下载一致性，再运行 `npm run build` 验证构建。将 JSON 与更新后的 TXT 一起提交。
4. 在 `npm run dev` 中查看标题、详情、检索和下载结果，尤其检查长标题与较长正文的实际布局。

`npm run dev` 启动前和 `npm run build` 构建前都会自动校验并导出。开发服务器运行期间，JSON 修改会更新页面；下载文件需再次执行 `npm run export:archives` 或重启开发服务器。

## 发布和保留编号

新增档案可填写一条从未发布的预留记录并去掉 `draft: true`，或在末尾按顺序追加下一个新编号。保持 X-001 为默认首页、X-004 为近况、X-025 为邮箱。已发布的条目不要重排或复用编号，收藏按 ID 定位。草稿不参与浏览、搜索、收藏、下载，导出会清理对应 TXT。仓库和打包数据公开，勿写入私密信息。

## 配图与创作过程

1. 下载原图放入 public/works，例如 X-041.jpg。需要单独的展示底图时，将可公开的 PNG 放入 art/works，例如 X-009.png。脚本会优先用它生成三级 WebP，PNG 不进入网站构建产物。在 src/works.ts 的 ARTWORKS 登记展示底图尺寸、标题和下载原图地址。
2. 使用装有 Pillow 的 Python 执行 `python scripts/prepare-works.py`。一并提交 preview 下的 224px 内嵌预览、thumb 下的 360px 画廊缩略图和 display 下的 1440px 展示图。构建自动生成 /gallery/ 轻量画廊，打开作品后才加载展示图。增删预览图后请重启开发服务。矢量图复用原文件。替换图片时同样重新生成。
3. 过程稿可选。在档案配置 `"processStage": "shading"`（排线稿）或 `"processStage": "ink"`（线稿），将对应的 WebP 放入 public/works/process，例如 X-009-shading.webp 或 X-016-ink.webp。轻量画廊提供直达链接，360° 拆解时才加载过程稿，点击画芯可切换成稿和过程稿。旧的 src/process 下的 sketch 和 ink 文件仍可用于三维拆解。请保留原始分层工程文件在本地。
4. 执行 `npm run build`、`npm run check:content`、`node --experimental-strip-types scripts/check-loop.mjs` 和 `node --experimental-strip-types scripts/check-archive.mjs`。

## 快捷访问

入口点选完整启动或快速进入，浏览器记住选择。档案模式按反引号打开终端，输入 help 查看命令，Esc 关闭。
