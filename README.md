# AI 个人学习导师

**作者：学习搭子（甲：模型与数据链路 · 乙：交互与工程链路）**

《计算与智能导论》团队作品（两人）。
仓库（Gitee，官方提交）：https://gitee.com/nuaa-huchenxin/ai-tutor ｜ GitHub 镜像：https://github.com/Huchenxin-qq/ai-tutor

冷启动问卷 → 结构化画像 → 阶段计划 → 主导师简报派活 → 多角色并行回答 → 回写记忆；
「补充」页录入一段话即可更新画像与记忆、触发计划重排；「导师」页可以自定义导师
（绑定 skill、选性格、只记关键词与方法）。

## 界面预览

| 对话：简报 → 多角色 → 仲裁 | 掌握度雷达图 | 自定义导师 |
|---|---|---|
| ![对话](docs/assets/chat.png) | ![雷达图](docs/assets/radar.png) | ![导师](docs/assets/tutors.png) |

截图来自 `LLM_MOCK=1` 的演示数据，不包含真实个人信息；更多截图在 `docs/assets/`。

## 快速开始

```powershell
python server.py          # 浏览器打开 http://127.0.0.1:8000
$env:LLM_MOCK="1"; python server.py   # 强制 mock，不花钱、可断网演示
python -m unittest        # 单元测试（58 个）
node scripts/ui_smoke.js  # 界面冒烟（先起 mock 服务；会改 mock 数据，跑前备份 data/）
python main.py demo       # 命令行版
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1   # 编译 C 记忆模块（可选）
```

环境：Python 3.12，**只用标准库**，无需 `pip install`；没有 Key 时自动走 mock，也可以断网演示。
有 Key 时在 `.env` 填 `LLM_BASE_URL / LLM_MODEL / LLM_API_KEY`（不进仓库）；也可在
「对话」页填自己的 Key（只存本机浏览器）。不填 Key 自动走 mock。

## 页面（8 个页签）

| 页签 | 作用 |
|---|---|
| 01 问卷 / 02 画像 | 15 题（3 条跳题规则）→ 字段定死的 JSON 画像 |
| 03 计划 | 阶段计划、版本与原因；四阶段学习路径时间线 |
| 04 对话 | 主导师简报 + 任务卡 → 学科/职业/心理 + 自定义导师并行 → 仲裁汇总；SSE 流式；可附图片/文档 |
| 05 打卡 | 可选信号：时长/自评 → 掌握度 → 重排；纯 SVG 掌握度雷达图 |
| 06 记忆 | 大类 → 标签、core/minor 分级、热点；改标签 / 删除 / 导出 |
| 07 补充 | 自由文本或上传文档（PDF / Word / PPT / Excel / txt / 图片）自动取文 → 记忆入库 + 画像增量更新 + 可选立即重排 |
| 08 导师 | 自定义导师：内置 / 粘贴 / 网址导入 skill，7 种性格可选，关键词记忆；可附图片（识图）与文档（文件解析）提问 |

## 图片 / 文档输入（按所配 API 而定）

- **补充信息**：可上传 PDF / Word(docx) / PPT(pptx) / Excel(xlsx) / txt / md / csv / json / 图片，识别出的文字会填进输入框、可再编辑。Word/PPT/Excel/txt 本地解析（免费）；PDF 与图片走 DeepSeek OCR（1.5 元/千页）。
- **04 对话 与 08 导师提问**：问题旁都能附最多 4 张图片 + 3 个文档（单图 ≤8MB、单文档 ≤20MB）；04 对话里附件会同时交给主导师（简报/派活）和每个下级导师，08 导师页直接给该导师。
  - 图片：OpenAI 兼容 `image_url`（data URL）；DeepSeek `deepseek-flash` 支持识图，其它模型看自身是否支持视觉；
  - 文档：DeepSeek Files API 解析（`text_recognition`；勾「图文解析」用 `rich_layout_recognition`），模型直接读文档；非 DeepSeek 官方接口回退为本地文字提取（txt/md/docx/pptx/xlsx）；
- 计费/演示：DeepSeek 文档解析按页计费；没有 Key 或 `LLM_MOCK=1` 时只做演示，不真正识别。
- 可选依赖：`python -m pip install -r requirements-optional.txt`（pypdf，BSD-3-Clause）→ PDF 可在**本地取文**（不花 OCR 费，非 DeepSeek 接口也能读文本型 PDF）；不装时 PDF 走 DeepSeek OCR 或提示转格式。核心功能仍只用标准库。
- 实现：`app/attachments.py`；接口 `POST /api/extract`，`/api/ask`、`/api/ask_stream`、`/api/tutor_ask`、`/api/tutor_ask_stream` 新增 `images` / `files` / `rich_layout` 字段。
- **填 Key 时的厂商推荐**：聚焦「04 对话」的 API Key 输入框（或点旁边的「推荐厂商」按钮）会弹出浮窗——首选 **DeepSeek 官方**（文本 + 识图 + 文档解析 + OCR，`deepseek-flash`）；另列通义千问、智谱、Kimi、硅基流动、OpenAI 这些 OpenAI 兼容备选（Base URL、模型类型、申请入口）。换厂商要同时改 `.env` 的 `LLM_BASE_URL` / `LLM_MODEL`；窗口里也写明「只有 DeepSeek 支持文档原生解析 + OCR」。

## 目录

| 路径 | 作用 |
|---|---|
| `app/` | 能力层：llm / brief / router / plan / classify / salience / hotness / mastery / memory / profile / lock / tutors / skills_fetch / attachments |
| `server.py` | 本地 HTTP 服务与 API（仅标准库） |
| `paths.py` | 源码 / 打包两用路径：`resource_path`（只读资源）、`data_dir`（可写 data/）、`open_browser`（自动开浏览器） |
| `memory/mem.c` | C99 双向链表 + 倒排索引（失败自动回退 Python） |
| `web/` | 单页界面（原生 JS）；`web/plugins/voice-input.js` 是可选语音输入插件 |
| `skills/` | 版本化提示词（planner / subject / career / psychology / brief / replan / replan_questions / profile_update / note_update / tutor_*） |
| `data/` | 运行期画像、计划、记忆库、分类体系、脱敏演示数据（运行期文件 git 忽略） |
| `docs/` | 作品介绍、PPT、作业要求核对、版权与第三方核对、交接文档、截图 |
| `tests/` | `python -m unittest` 单元测试 |
| `scripts/` | 文档/PPT 生成、截图、接口回归（check_api）、界面冒烟（ui_smoke）、并发压测脚本 |
| `certs/` | TLS 根证书 bundle（Mozilla CA，仅打包后的 exe 做 HTTPS 校验时兜底用） |
| `.thirdparty/` | 两个 MIT 提示词原件与许可文件，来源见 `THIRD_PARTY.md` |

## 文档入口

- 最终提交件：`docs/` 下官方命名的 PDF、PPTX（各 28 页 / 16 页；文件名按作业要求含姓名学号，这里不重复展示）
- 可编辑源：`docs/作品介绍.docx`、`docs/作品介绍.md`、`docs/展示PPT.pptx`
- 官方要求逐条核对：`docs/作业要求核对.md`；版权与第三方自查：`docs/版权与第三方核对.md`
- 交接与分工：`docs/项目进度与交接.md`、`docs/任务分配总表.md`
- AI 参与说明：`docs/作品介绍.md` §3.3
- 文档索引：`docs/README.md`；GitHub 上传核对：`docs/GitHub上传核对.md`
- 学习/使用说明（前端·后端·怎么用）：`docs/前端后端与使用说明.md`

## 测试与质量

- 58 个单元测试：`python -m unittest`（覆盖画像、记忆契约、检索、缓存、流式解析、导师、skill 抓取、附件解析等）；
- 接口回归：`scripts/check_api.py`（mock，覆盖检索、sensitive 同意、SSE、补充合并调用、回答缓存）；
- 界面冒烟：`scripts/ui_smoke.js`（Edge 无头跑 13 项主流程，含上传附件、Key 推荐浮窗与手机端导航）；
- GitHub Actions：`.github/workflows/tests.yml` 每次 push 自动跑单元测试（mock，不调用模型、不花钱）。

## 打包成 Windows exe（免 Python）

- 产物：`dist/ai-tutor.exe`（单文件，约 13 MB）+ `dist/data/`；双击 exe 启动本地服务并自动打开 `http://127.0.0.1:8000`。
- 首次运行会在 exe 同目录创建 `data/`，并把随包的种子/题库/分类表复制进去；之后的画像、计划、记忆、导师都写在这里（便携，不写注册表）。
- 默认 **mock 模式**（不花钱、可断网演示）；要用真模型：把 `.env` 放到 exe 同目录（`LLM_BASE_URL / LLM_MODEL / LLM_API_KEY`），或在「04 对话」页填 Key。**Key 不会写进 exe**。
- 重新打包：Windows 运行 `build.bat`（需 Python 3.12，自动装 PyInstaller）；macOS/Linux 运行 `./build.sh`（`--add-data` 用冒号）。产物在 `dist/`（已 gitignore）。
- 打包进只读资源的：`web/`、`skills/`、`data/seed/`、`data/taxonomy.json`、`certs/ca-bundle.pem`、`memory/mem.exe`（仅 Windows）。`paths.py` 统一处理资源路径、可写 `data/` 与自动开浏览器。
- 打包相关文件：`build.bat`、`build.sh`、`paths.py`、`requirements-optional.txt`（pypdf，可选）。

## 许可与第三方

- 代码、提示词、文档、图表为本作品原创；AI 参与情况见 `docs/作品介绍.md` §3.3。
- 复用了两个 MIT 许可的提示词结构：`study-coach`、`bloom-tutor`。原件与 `LICENSE` 在 `.thirdparty/`，来源与改造点见 `THIRD_PARTY.md`。
- 仓库根目录已加 **MIT LICENSE**（© 2026 学习搭子），与两个 MIT 第三方 skill 兼容；第三方原件、许可与改造点仍保留在 `.thirdparty/` 与 `THIRD_PARTY.md`。
- 模型：DeepSeek API；调用需自备 key，key 不入库。

## 任务分配（细分）

### 甲 —— 模型与数据链路

| 任务 | 具体做了什么 | 主要文件 |
|---|---|---|
| 后端服务 | HTTP API、SSE 流式、访问码与限流、学生自备 Key 透传、静态 gzip、同问题回答缓存 | `server.py` |
| 模型调用 | OpenAI 兼容接口、低推理强度、截断重试、逐 token 流式 `chat_stream`、usage 与缓存命中统计、mock 兜底 | `app/llm.py` |
| 简报与派活 | 主导师简报、任务卡、角色路由、上下文按角色裁剪、结果汇总 | `app/brief.py`、`app/router.py` |
| 计划引擎 | 问卷 → 计划、版本历史、打卡重排、问题驱动重排、每 3 问自动重排（含合并调用） | `app/plan.py` |
| 记忆与画像 | 分类打标、重要性分级、热度、检索、画像增量更新、C 记忆模块、文件写锁 | `app/classify.py`、`app/salience.py`、`app/hotness.py`、`app/memory.py`、`app/profile.py`、`app/lock.py`、`memory/mem.c` |
| 自定义导师 | skill × 性格 × 关键词记忆、在线 skill 抓取、内置 skill 精简改编 | `app/tutors.py`、`app/skills_fetch.py`、`skills/tutor_*.md` |
| 提示词 | 问卷简报、学科/职业/心理、计划、重排、画像更新等版本化提示词 | `skills/*.md` |
| 测试与验证 | 58 个单元测试、接口回归、真实 API 流式验证、界面冒烟脚本 | `tests/`、`scripts/check_api.py`、`scripts/ui_smoke.js` |
| 文档 | 作品介绍 §1–§2（怎么想到、怎么做）、§5（法规伦理）；架构图与踩坑 | `docs/作品介绍.md`、`docs/assets/arch.*` |
| 仓库与发布 | Gitee、GitHub 镜像、README、MIT LICENSE、GitHub Actions、提交与命名 | `README.md`、`LICENSE`、`.github/` |

### 乙 —— 交互与工程链路

| 任务 | 具体做了什么 | 主要文件 |
|---|---|---|
| 页面结构 | 8 个页签的布局、深绿主题、移动端适配（≤640px 把 07/08 收进「更多」） | `web/index.html`、`web/style.css` |
| 交互逻辑 | 15 题问卷与 3 条跳题、画像、计划、对话三栏 + SSE 逐事件渲染、打卡、记忆与隐私中心、导师页 | `web/app.js` |
| 可视化 | 纯 SVG 掌握度雷达图、四阶段学习路径时间线 | `web/app.js` |
| 体验细节 | toast、自定义确认框、按钮 loading/防连点、语音输入插件 | `web/app.js`、`web/plugins/voice-input.js` |
| 文档与 PPT | 作品介绍 §4「效果如何」（截图、实测、局限）、PPT 可视化页；PPT 排版与检查 | `docs/作品介绍.md`、`docs/展示PPT.pptx` |
| 提交证据 | `b6fbdd0`「[乙] F2 雷达图 + F3 时间线 + 文档效果章节 + PPT 可视化页」 | git 记录 |

### 共同完成

- 选题与需求、接口契约（画像字段；记忆字段 `id|date|source|type|tags|sensitivity|tier|text` 不可变）；
- 架构图确认、伦理与法规核对、AI 使用说明（§3.3）；联调、交叉校对与最终审改；
- 提交、官方命名（作品名称-团队名称-学号姓名）与最终验收。

### AI 助手（如实说明）

按两人的方向与指令起草、修改代码/测试/文档/PPT 初稿并跑验证，不代替两人确认事实与观点；详见 `docs/作品介绍.md` §3.3。

> 编号任务表（D/F/W 系列）见 `docs/任务分配总表.md`；职责边界：`app/*` 归甲、`web/*` 归乙、`docs/*` 共写。

> 文档与 PPT 初稿由 AI 生成，两人审改；实测数据只在 `docs/作品介绍.md` §4.3 给出。
