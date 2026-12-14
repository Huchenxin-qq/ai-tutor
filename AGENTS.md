# AGENTS.md —— 本项目的约定

## 单一事实来源

- 唯一仓库：Gitee 上的本项目。所有产出先落盘到 `docs/`、`data/`、`skills/`，不许只留在聊天窗口。
- 同一时刻同一个文件只允许一个人（或一个 AI）动笔；改动前先看 `git status`。

## 目录

```
main.py llm.py memory.py       # 程序
memory/mem.c                   # C 记忆模块
skills/*.md                    # 提示词模板（版本化）
data/seed/                     # 固定演示数据，只读
data/experiences.txt           # 运行期记忆库（git 忽略）
docs/                          # 作品文档
```

## 经历条目字段（不可随意改）

`data/experiences.txt` 每行一条，竖线分隔，正文放最后且不得含 `|`：

```
id|date|source|type|tags|sensitivity|tier|text
```

- `source`：self / survey / review / qa / sub-ai
- `type`：大类 key，取值见 `data/taxonomy.json`（subject 学习 / goal 目标 / ability 能力 / psychology 心理 / constraint 约束 / method 方法）
- `tags`：小类标签，英文逗号分隔，无空格；优先取自 taxonomy，允许补充新标签
- `sensitivity`：public / normal / sensitive
- `tier`：core（核心）/ minor（次要）/ skip 不落盘；由 `app/salience.py` 判定

**改字段 = 改契约**，必须同时改 `mem.c`、`memory.py`、本文件，并通知另一个人。

## 代码风格

- Python 3.12，只用标准库（`urllib`，不引第三方包），函数短、单文件不超过 300 行。
- C99，`-Wall` 无警告；不引第三方库；只在本地做数据结构，不发 HTTP。
- 中文注释可以，变量名英文。

## 谁主笔

- 甲：`llm.py`、`main.py` 的模型链路、`skills/` 提示词。
- 乙：问卷页面、打卡界面、可视化、`docs/`、PPT。
- 共同：架构图、伦理章节、演示脚本。

## 禁止

- 不把 `sensitive` 条目原文发给任何外部接口（除非用户当次单独同意）。
- 不提交 `.env`、API key、真实个人数据；仓库里只放脱敏演示数据。
- 不编造引用与法规编号；不确定就写「待核实」。
- 不把 AI 产出当原创不说明；`docs/作品介绍.md` 要如实写 AI 参与。
