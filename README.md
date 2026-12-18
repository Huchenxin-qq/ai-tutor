# AI 个人学习导师

**作者：胡晨鑫（甲，162610131） · 艾义欣（乙，162610129）**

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
python -m unittest        # 单元测试（42 个）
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
| 04 对话 | 主导师简报 + 任务卡 → 学科/职业/心理 + 自定义导师并行 → 仲裁汇总；SSE 流式 |
| 05 打卡 | 可选信号：时长/自评 → 掌握度 → 重排；纯 SVG 掌握度雷达图 |
| 06 记忆 | 大类 → 标签、core/minor 分级、热点；改标签 / 删除 / 导出 |
| 07 补充 | 自由文本 → 记忆入库 + 画像增量更新 + 可选立即重排 |
| 08 导师 | 自定义导师：内置 / 粘贴 / 网址导入 skill，7 种性格可选，关键词记忆 |

## 目录

| 路径 | 作用 |
|---|---|
| `app/` | 能力层：llm / brief / router / plan / classify / salience / hotness / mastery / memory / profile / lock / tutors / skills_fetch |
| `server.py` | 本地 HTTP 服务与 API（仅标准库） |
| `memory/mem.c` | C99 双向链表 + 倒排索引（失败自动回退 Python） |
| `web/` | 单页界面（原生 JS）；`web/plugins/voice-input.js` 是可选语音输入插件 |
| `skills/` | 版本化提示词（planner / subject / career / psychology / brief / replan / replan_questions / profile_update / note_update / tutor_*） |
| `data/` | 运行期画像、计划、记忆库、分类体系、脱敏演示数据（运行期文件 git 忽略） |
| `docs/` | 作品介绍、PPT、作业要求核对、版权与第三方核对、交接文档、截图 |
| `tests/` | `python -m unittest` 单元测试 |
| `scripts/` | 文档/PPT 生成、截图、接口回归（check_api）、界面冒烟（ui_smoke）、并发压测脚本 |
| `.thirdparty/` | 两个 MIT 提示词原件与许可文件，来源见 `THIRD_PARTY.md` |

## 文档入口

- 最终提交件（官方命名）：`docs/AI个人学习导师-学习搭子-162610131胡晨鑫 162610129艾义欣.pdf`、`.pptx`（各 24 页 / 16 页）
- 可编辑源：`docs/作品介绍.docx`、`docs/作品介绍.md`、`docs/展示PPT.pptx`
- 官方要求逐条核对：`docs/作业要求核对.md`；版权与第三方自查：`docs/版权与第三方核对.md`
- 交接与分工：`docs/项目进度与交接.md`、`docs/任务分配总表.md`
- AI 参与说明：`docs/作品介绍.md` §3.3
- 文档索引：`docs/README.md`；GitHub 上传核对：`docs/GitHub上传核对.md`

## 测试与质量

- 42 个单元测试：`python -m unittest`（覆盖画像、记忆契约、检索、缓存、流式解析、导师、skill 抓取等）；
- 接口回归：`scripts/check_api.py`（mock，覆盖检索、sensitive 同意、SSE、补充合并调用、回答缓存）；
- 界面冒烟：`scripts/ui_smoke.js`（Edge 无头跑 10 项主流程，含手机端导航）；
- GitHub Actions：`.github/workflows/tests.yml` 每次 push 自动跑单元测试（mock，不调用模型、不花钱）。

## 许可与第三方

- 代码、提示词、文档、图表为本作品原创；AI 参与情况见 `docs/作品介绍.md` §3.3。
- 复用了两个 MIT 许可的提示词结构：`study-coach`、`bloom-tutor`。原件与 `LICENSE` 在 `.thirdparty/`，来源与改造点见 `THIRD_PARTY.md`。
- 仓库根目录已加 **MIT LICENSE**（© 2026 胡晨鑫、艾义欣），与两个 MIT 第三方 skill 兼容；第三方原件、许可与改造点仍保留在 `.thirdparty/` 与 `THIRD_PARTY.md`。
- 模型：DeepSeek API；调用需自备 key，key 不入库。

## 作者与分工

| 成员 | 学号 | 负责 |
|---|---|---|
| 胡晨鑫（甲） | 162610131 | 模型与数据链路：`app/*`、`server.py`、`memory/mem.c`、`skills/*` 提示词、Gitee |
| 艾义欣（乙） | 162610129 | 交互与工程链路：`web/*`、可视化（雷达图 / 时间线）、PPT 排版、文档效果章节 |
| 共同 | — | 接口契约、架构图、伦理章节、联调与交叉校对 |

详见 `docs/作品介绍.md` §3.1 与 `AUTHORS`。

> 文档与 PPT 初稿由 AI 生成，两人审改；实测数据只在 `docs/作品介绍.md` §4.3 给出。
