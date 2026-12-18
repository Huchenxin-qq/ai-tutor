# 第三方来源

复用的 skill / 提示词 / 开源项目在此登记。**未登记即视为未使用。**

| 名称 | 来源链接 | 许可 | 本人改造点 |
|---|---|---|---|
| study-coach | https://github.com/Daniel-Sun-9527/study-coach-skill | MIT | 取其诊断、计划、先测后讲、复盘的工作流，改写为单轮系统提示词 `skills/planner.md`；去掉 Anki/Obsidian 输出 |
| bloom-tutor | https://github.com/Li-Evan/Bloom | MIT | 取其苏格拉底守则与「一次一个知识点」，改写为单轮 `skills/subject.md`；去掉文件夹/大纲流程 |

原始文件留档在 `.thirdparty/`，便于核对。

说明：只复用「计划生成、诊断提问、复盘话术」的提示词结构；画像、记忆、路由、汇总与界面为本作品原创。

## 自定义导师用的精简版（2026-12-18 补）

- `skills/tutor_study_coach.md`：由 `.thirdparty/study-coach.SKILL.md` 精简改写（去掉 Anki/Obsidian 输出与模板文件），用作内置导师 skill `study-coach`；
- `skills/tutor_bloom.md`：由 `.thirdparty/bloom.SKILL.md` 精简改写（去掉文件夹/学习日志/大纲流程），用作内置导师 skill `bloom-tutor`；
- 两份精简版文件头都保留了原项目链接与 MIT 许可说明；原始文件与 `.thirdparty/*.LICENSE` 继续留档。
