# AI 个人学习导师

《计算与智能导论》团队作品（两人）。仓库：https://gitee.com/nuaa-huchenxin/ai-tutor

冷启动问卷 → 结构化画像 → 阶段计划 → 主导师简报派活 → 多角色并行回答 → 回写记忆；
「补充」页录入一段话即可更新画像与记忆、触发计划重排；「导师」页可以自定义导师
（绑定 skill、选性格、只记关键词与方法）。

## 快速开始

```powershell
python server.py          # 浏览器打开 http://127.0.0.1:8000
$env:LLM_MOCK="1"; python server.py   # 强制 mock，不花钱、可断网演示
python -m unittest        # 单元测试（42 个）
node scripts/ui_smoke.js  # 界面冒烟（先起 mock 服务；会改 mock 数据，跑前备份 data/）
python main.py demo       # 命令行版
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1   # 编译 C 记忆模块（可选）
```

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

> 文档与 PPT 初稿由 AI 生成，两人审改；实测数据只在 `docs/作品介绍.md` §4.3 给出。
