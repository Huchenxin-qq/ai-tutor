# AI 个人学习导师

《计算与智能导论》团队作品（两人）。当前进度：**窄链路已跑通**
（问卷 → 画像 → 计划 → 下级角色 → 汇总 → 回写），可离线用 mock 演示。

仓库：https://gitee.com/nuaa-huchenxin/ai-tutor

## 快速开始

```powershell
python main.py demo                     # 完整演示一遍
python main.py ask "我高数极限学不会"    # 单次提问
python main.py mem find 数学            # 查记忆库（走 C 模块）
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1   # 编译 C 记忆模块（可选）
```

没编译 C 模块时，Python 会自动用等效的纯 Python 实现，演示不受影响。

## 目录

| 路径 | 作用 |
|---|---|
| `main.py` | 主循环：问卷、计划、路由、汇总、回写 |
| `llm.py` | 模型抽象层：OpenAI 兼容 + mock 降级 |
| `memory.py` | 记忆库读写，优先调用 C 模块 |
| `memory/mem.c` | 双向链表 + 倒排索引，输出 JSON |
| `skills/*.md` | 主导师与三个下级角色的提示词模板 |
| `data/seed/` | 固定演示数据（问卷、经历） |
| `docs/` | 作品介绍、答辩要点 |

## 接真实模型

默认 **mock 模式**，不需要网络。要接真实模型，设三个环境变量：

```powershell
$env:LLM_BASE_URL = "https://api.deepseek.com/v1"
$env:LLM_API_KEY  = "sk-..."
$env:LLM_MODEL    = "deepseek-chat"
```

注意：DSH 客户端里登录的 DeepSeek 官方账号**不是** API key，程序要发请求仍然需要单独申请。
换通义 / 智谱 / Kimi 只改 `LLM_BASE_URL` 和 `LLM_MODEL`。
