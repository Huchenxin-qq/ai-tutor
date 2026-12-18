# GitHub 上传核对

> 整理时间：2026-12-18
> 一句话：**官方原文写的是 Gitee**；GitHub 先做镜像/备份。若要把提交链接换成 GitHub，先确认老师接受，再按第 4 节改文档链接并重出 PDF/PPT。
> **2026-12-18 晚更新**：GitHub 镜像**保持 Public**（甲希望公开，不然白做）；README/AUTHORS/LICENSE 公开面署名用团队名「学习搭子」+ 甲/乙，不写实名学号；官方 PDF/PPT 按作业要求保留实名。详见 §8。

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
- [x] 根目录 LICENSE：已加 **MIT**（`LICENSE`，© 2026 胡晨鑫、艾义欣）；第三方 MIT 声明保留；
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

## 5 已定方案（2026-12-18，甲授权「你来安排」）

- **GitHub 定位：镜像**——Gitee 继续作为官方提交链接（作品介绍 / PPT 里的 Gitee 链接不动）；GitHub 用于展示与备份。
- **仓库**：Public，名字 `ai-tutor`，默认分支 `main`（建库时不要勾 README/.gitignore/license）。
- **根 LICENSE**：MIT（`LICENSE`，© 2026 胡晨鑫、艾义欣）；第三方 MIT 声明保留。
- **About 简介（Description，约 100 字）**：`《计算与智能导论》团队作品：有画像、记忆与反馈闭环的 AI 个人学习导师。问卷→画像→计划→主导师简报派活→多角色并行流式回答→回写记忆；Python 3.12 标准库 + 原生 JS，可 mock 离线演示。作品介绍与 PPT 在 docs/。`
- **Topics**：`llm` `education` `learning-assistant` `python` `vanilla-js` `sse`
- **推 GitHub 的快捷脚本**：`push-to-github.ps1 -RemoteUrl "https://github.com/<用户名>/ai-tutor.git"`（保留 Gitee 的 origin，只加 `github` 远端并推 `main`）。
- **拿到 GitHub URL 后还要做的**：README 顶部加「GitHub 镜像：URL」；验证 Actions 绿、README 截图能显示、无痕窗口能打开、`git ls-remote github refs/heads/main` 与本地 `HEAD` 一致。

## 6 完成记录（2026-12-18）

- 仓库已建并推送：https://github.com/Huchenxin-qq/ai-tutor （Public、默认分支 `main`、SHA-1）。
- 做法：用本机已有 SSH 公钥在 GitHub 加了一把 key（标题 `ai-tutor-lenovo`，Settings → SSH and GPG keys），本地 remote `github` 指 `git@github.com:Huchenxin-qq/ai-tutor.git`，`git push -u github main` 成功；之后提交同时推 Gitee 与 GitHub。
- 踩坑：第一次建仓时哈希算法选了 GitHub 的 **SHA-256（Preview）**，本地历史是 SHA-1，push 报 `the receiving end does not support this repository's hash algorithm`；GitHub 不支持改哈希算法，于是删掉空仓、用默认 **SHA-1** 重建后再推。以后建仓时「Choose hash algorithm」要确认是 SHA-1。
- 网络：DevSidecar 的「Git.exe代理」开着（`http.proxy=http://127.0.0.1:31181`）；git 的 HTTPS 走它，SSH 直连 GitHub；Gitee 在它的排除列表里直连。
- 验证：`git ls-remote github refs/heads/main` 与本地 `HEAD` 一致；GitHub Actions `tests` 两次运行均 success；GitHub 上 README 顶部已显示 Gitee / GitHub 两个链接。
- 可选未做：仓库 Topics（About 旁的齿轮里贴 `llm education learning-assistant python vanilla-js sse`）。

## 7 作者署名（2026-12-18 补）

- README 顶部已写「作者：胡晨鑫（甲，162610131） · 艾义欣（乙，162610129）」，并加「作者与分工」表；新增 `AUTHORS` 文件；`LICENSE` 版权人本来就是两人。
- GitHub 的 Contributors 列表只统计能匹配到 GitHub 账号的提交作者：目前只有 `Huchenxin-qq`（1 次贡献）。历史里 `艾义欣 <162610129@nuaa.edu.cn>` 的 1 个提交（`b6fbdd0`）和 `team` 的 31 个提交都没匹配到账号。
- 让艾义欣出现在 Contributors：用 **162610129@nuaa.edu.cn** 注册 GitHub 并验证这个邮箱（或把它加到账号的 Emails），GitHub 会自动关联历史提交；再在仓库 Settings → Collaborators 邀请她。

## 8 署名与公开范围（2026-12-18 晚，最终状态）

- 过程：先因「不想把实名学号挂公开平台」把 GitHub 改成 Private；甲随后表示「做镜像不公开就白做了」→ 已改回 **Public**（同一仓库、同一 URL，历史与文件都没变）。最终：**Gitee 公开 + GitHub 公开**。
- 公开面署名：
  - README 顶部作者行 → 「学习搭子（甲：模型与数据链路 · 乙：交互与工程链路）」；README 任务分配（细分）与 `AUTHORS` 都用 **甲/乙**，不写实名学号；`LICENSE` 版权人 → 学习搭子；
  - README 不列含姓名的官方文件名，写「docs/ 下官方命名的 PDF、PPTX」。
- **仍会公开的实名信息**（作业要求，和 Gitee 上一样）：
  - `docs/` 里官方命名的 PDF/PPT 文件名与封面有真实姓名、学号（作业硬性命名要求）；
  - `作品介绍.md`、`build_ppt.py` 等生成源里也有姓名/学号；
  - git 历史里有 `艾义欣 <162610129@nuaa.edu.cn>` 的 1 个提交、`huchenxin <3632504073@qq.com>`，以及早期占位作者 `team`。
  - 若要「公开但完全不实名」：需要重写 git 历史（filter-repo）+ 对 docs/PDF/PPT 全部脱敏，属于另一项大改；目前**没有做**。
- Contributors：GitHub 只统计匹配到 GitHub 账号的提交者，目前只有 `Huchenxin-qq`。艾义欣没有账号，**不需要**为 Contributors 注册；若以后想协作，注册后由 Settings → Collaborators 邀请即可。
- 验证：未登录 API 返回 **200**（公开生效）；本地与远端 `main` = `291a568`；Actions 5 次运行均绿；README 顶部镜像链接可用。
