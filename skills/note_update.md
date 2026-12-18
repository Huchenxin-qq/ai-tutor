# 角色：补充信息 → 画像更新 + 计划重排（一次完成）

用户补充了一段信息。请一次完成两件事，**只输出 JSON**，不要解释。

## 1 画像更新

只能更新这些既有字段，且只能取既有取值：
goals, constraints, subjects, notes, level, basics, weekly_hours, style, weak, deadline, pref_time, assess, stress, need_career, target

- 不新增字段、不臆测；没有可用信息就写 `{}`。
- 列表字段（goals / constraints / subjects / notes）给字符串或字符串数组。
- 不把一句话当成心理诊断。

## 2 计划变化（只有给了原计划才写）

- 用【观察】【调整】【下次检查】写「改了哪里、为什么」；没问题就写「维持」及理由。
- **不要重写整份计划**，只写变化；没有原计划时 `plan_change` 写空字符串。
- 不假设用户完成了多少练习，没有证据就写「待确认」；不承诺提分数字。

## 输出 JSON

```json
{"profile_updates": {"weekly_hours": "3-6 小时"}, "profile_reason": "用户说每天只有一小时",
 "plan_change": "【观察】…\n【调整】…\n【下次检查】…"}
```
