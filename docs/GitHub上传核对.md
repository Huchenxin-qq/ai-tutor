# GitHub 上传核对

> 整理时间：2026-12-18
> 一句话：**官方原文写的是 Gitee**；GitHub 先做镜像/备份。若要把提交链接换成 GitHub，先确认老师接受，再按第 4 节改文档链接并重出 PDF/PPT。

## 1 官方要求对照（作品作业截图 / 方案与提纲）

| 官方要求 | 现在在哪 | 状态 |
|---|---|---|
| 作品介绍文档：怎么想到、怎么做、怎么分工、效果、其他 | `docs/AI个人学习导师-学习搭子-162610131胡晨鑫 162610129艾义欣.pdf`（24 页，五节齐全） | 完成 |
| 作品展示 PPT：构思、技术创新点、法规伦理、使用说明 | `docs/AI个人学习导师-学习搭子-162610131胡晨鑫 162610129艾义欣.pptx`（16 页，含备注） | 完成 |
| 作品全部内容上传到 Gitee，链接写进作品介绍文档 | https://gitee.com/nuaa-huchenxin/ai-tutor ；链接在 PDF 封面 / §5.3 / 附录 B；README 顶部 | 完成（Gitee） |
| 命名：作品名称-团队名称-学号姓名 | 文件名与封面均为「AI个人学习导师-学习搭子-162610131胡晨鑫 162610129艾义欣」 | 完成 |
| 截止 2027-01-03 17:00 | — | — |

**⚠ GitHub 不是官方指定的平台**：作业截图原话是「作品全部内容上传到 Gitee，链接写在作品介绍文档里」。最稳的做法：**Gitee 保持原样作为提交链接，GitHub 作为镜像**；不要在没确认老师态度前把文档里的 Gitee 链接删掉。

## 2 GitHub 侧要求（要让仓库「能直接交货」）

- [x] 仓库内容完整：代码、提示词、测试、文档、PDF/PPT、截图、第三方许可都在 git 里（92 个跟踪文件，最新提交见 `git log -1`）；
- [x] `main` 是唯一分支名、默认分支；
- [x] `.env`、真实 key、运行期数据（画像/计划/记忆/导师）都没有入库（见 `.gitignore`）；
- [x] 最大文件约 2.1 MB（`作品介绍.docx`），没有接近 GitHub 100 MB 限制的文件；
- [x] 两个 MIT 第三方 skill 的原件、LICENSE、`THIRD_PARTY.md` 都在；
- [x] README 有项目简介、界面预览、快速开始、目录、文档入口、测试与许可；
- [x] 单元测试 42 个；`.github/workflows/tests.yml` 让 GitHub Actions 每次 push 自动跑（mock，不花钱、不需要 key）；
- [ ] **仓库要 Public**（私有仓库老师打不开，影响验收/给分）；
- [ ] 仓库名建议 `ai-tutor`（与 Gitee 一致）；
- [ ] 根目录 LICENSE：目前没有（默认保留所有权利）。要不要加 MIT 由两人决定——公开仓库通常建议加，但不是作业硬性要求；
- [ ] 仓库 About：建议描述「《计算与智能导论》团队作品：有画像、记忆与反馈闭环的 AI 个人学习导师」；Topics 建议 `llm`、`education`、`learning-assistant`、`python`、`vanilla-js`、`sse`。

## 3 在新对话里做账号与上传（给甲/乙的操作单）

1. 打开 https://github.com 注册或登录（建议开 2FA；账号用你自己常用的邮箱）。
2. 右上角 `+` → **New repository**：
   - Repository name：`ai-tutor`；Description 可填上面那句；
   - 选 **Public**；
   - **不要**勾 Add a README / .gitignore / license（要空仓库，避免和本地历史冲突）。
3. 三种上传方式选一种：
   - **A（推荐，新对话里让 AI 来推）**：把仓库 HTTPS 地址 `https://github.com/<用户名>/ai-tutor.git` 和一个 **fine-grained PAT**（只勾这个仓库、Contents 读写，别给全账号权限）发给 AI；AI 会 `git remote add github ...` 并 `git push -u github main`。用完可以在 GitHub 里撤销该 token。
   - **B（自己在本机推）**：
     ```powershell
     cd ai-tutor
     git remote add github https://github.com/<用户名>/ai-tutor.git
     git push -u github main
     ```
     第一次会弹浏览器登录或要 PAT。
   - **C（网页导入，最省事）**：GitHub → `+` → **Import repository** → 填 Gitee 地址 `https://gitee.com/nuaa-huchenxin/ai-tutor.git` → 起名 `ai-tutor` → 选 Public → Begin import。公开仓库不需要凭据，会把代码和历史一起导过去。
4. 推完把仓库 URL 发我，我做收尾：
   - README 顶部加 GitHub 链接（Gitee 仍作官方提交链接时，写成「Gitee（官方提交）｜GitHub（镜像）」）；
   - 设置 About / Topics（网页上点齿轮填写）；
   - 检查 Actions 是否绿、README 图是否显示、无痕窗口能否打开。
5. 验收：无痕窗口打开 `https://github.com/<用户名>/ai-tutor` → README 正常 → 点 `docs/` 能看到 PDF → `git ls-remote github refs/heads/main` 与本地 `HEAD` 一致。

## 4 如果把「提交链接」改成 GitHub（需要改的地方）

官方原话是 Gitee；**只有老师确认可以用 GitHub 时才做**。需要同步改这些位置（当前均为 Gitee 地址）：

| 位置 | 现在的内容 | 要改成 |
|---|---|---|
| `docs/作品介绍.md` 第 5 行（封面） | `> 仓库：https://gitee.com/nuaa-huchenxin/ai-tutor` | GitHub URL（可保留 Gitee 作为「另见」） |
| `docs/作品介绍.md` §3.1 分工 / §3.2 协作方式 | 提了「Gitee」 | 「GitHub / Gitee」或统一 GitHub |
| `docs/作品介绍.md` 附录 B | `Gitee 仓库 \| 已推送：…` | GitHub 仓库 URL |
| `scripts/build_ppt.py` 最后一张幻灯片 | Gitee URL | GitHub URL（重生成 PPT） |
| `README.md` 顶部 | Gitee URL | GitHub URL |
| `docs/作业要求核对.md` / `docs/版权与第三方核对.md` | 提到 Gitee | 同步措辞 |

改完要重新导出：`作品介绍.docx` → PDF，`展示PPT.pptx` → 官方命名 `.pptx`（联系 AI 做，命令见 `scripts/`）。**不建议两边链接混着不统一**，评委会对不上。

## 5 待你们拍板（不复杂，回一句就行）

1. GitHub 是「镜像」还是「主仓库/提交链接」？→ 建议先镜像，Gitee 继续作为官方提交链接；
2. Public 还是 Private？→ 建议 Public（最终提交时一定公开）；
3. 要不要加根目录 `LICENSE`（MIT）？→ 不是硬性要求，你俩定。
