# 合一版专用源码

先读根规则、[合一技术正本](../../docs/UNIFIED_MAINTENANCE.md)和[人工裁定](../../docs/HUMAN_DECISIONS.md)。

- 此目录只放合一版专用的新增或替换文件。v2.0 由 [unified.json](../../audit/allowlists/unified.json) 逐项确定。v2.1 只取 [新来源映射](../../audit/allowlists/unified_v21.json) 中指向本目录的文件，其余改动另存于 [unified_v21](../unified_v21/AGENTS.md)。同一游戏相对路径只能选一个来源。
- 本文件仅供维护。不要在这里放测试件、打包元数据、附件、存档、生成缓存或另一份完整源码。未经核准的新文件会阻止构建。
- 不覆盖原版路径。修改任何写入条件前核本人、所属、实际岗位、当日规则、DLC、同党竞争者和他岗。留置人物、编校疑点、姓名与科学家按人工裁定处理。
- 下版提案在隔离副本先运行 `python tools/plan_unified.py`。不得为让静态检查通过而直接更新锁定摘要。复核同名键、转引和旧档后，依本次授权决定能否更新登记与测试。
