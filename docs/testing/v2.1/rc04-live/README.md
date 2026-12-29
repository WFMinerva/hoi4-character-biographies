# RC04 双语包发布前五局回归

2026 年 12 月 29 日，代理在 HOI4 1.20.2.1（`0f3f565d9`）隔离环境中运行五局。五局均装载成功，退出码均为 0。**本组的两语取词、指定头像显示和同版跨语言冷读通过复核。** 日志检查器五局均报 `FAIL`，下表保留原判。逐项复核未发现由本包新增的错误。发布后的订阅实载、原兼容版旧档、原生三档手选和动态上台另验。

[逐项清单](清单.md) · [实测范围与原始问题](../../../../workbench/cards/010_RC04双语终稿合入.md) · [归档摘要清单](SHA256SUMS.txt)

五局使用的 RC04 压缩包与 v2.1 候选下载件逐字节一致，SHA-256 为 `1feba1a2c36c0a01e4c18bb08663daedb545c837441020eb8af6e593354446f8`。包内仍是 `china_bio_v2.0/`、`china_bio_v2.0.mod` 和存档识别名 `china_bio_lite_v130i`。本次机主免本人复测，授权依据代理实测决定转正。五局均在工坊更新前执行。

## 机器原判与逐项复核

| 轮次 | 白名单外签名数 | error.log 行数与无包基线 | game.log 额外告警 | 复核证据 |
| --- | ---: | --- | --- | --- |
| finalzh | FAIL 67 | 83 对 83，逐条及次数一致 | 0 | [简中取词](finalzh/receipt.json) |
| finalen | FAIL 548 | 54 对 54，逐条及次数一致 | 494 条均为取词输出 | [英文取词及命中编号](finalen/receipt.json) |
| nativezh | FAIL 67 | 83 对 83，逐条及次数一致 | 0 | [简中新开](nativezh/receipt.json) |
| colden | FAIL 65 | 81 对 83，州名对齐后少 2 条，无新增 | 0 | [跨语言冷读](colden/receipt.json) |
| nativeen | FAIL 54 | 54 对 54，逐条及次数一致 | 0 | [英文新开](nativeen/receipt.json) |

五局的 `text.log` 都是 0 字节。`setup.log` 每局 1,555 行，工具按名称计数均为 0。装载依据取各局 `receipt.json` 的注册、版本、日期及对应的游戏画面。原生三局只有小传，另两局增加取词模块，不能用后两局推断原生菜单操作。

**错误条目。** 同一游戏修订的[1936 英文利比里亚无包记录](comparison/baseen.json)和[1939 简中日本无包记录](comparison/basezh.json)保留去掉实时时分秒的逐行内容及源文件摘要。1936 取词局为日本，对照局为利比里亚。对每局 `logs/error.log` 去掉首组时间戳、行末空白，保留游戏内日期。按 `receipt.json` 的 `error_comparison.state_names` 对齐州名后，比较整行文本与出现次数。冷读局把 Böhmen 和 Mähren 分别对齐到波默恩、摩拉维亚，少的是立陶宛和土耳其开局时各一条缺空军基地的提示。

**英文关键词。** 检查器会在小传正文中匹配英文错误词。逐一提取 [494 个命中编号](finalen/receipt.json)后，全部落在 `CBnnnn<正文>` 行。按编号与[预期表](finalen/expected.tsv)核对，每个值都匹配。预期表保留复核时的键、组别和期望摘要。按 UTF-8、LF 读 `game.log`，用正则 `(?m)CB(\d{4})<([^>]*)>$` 提取编号和内容，第二组可跨行。对第二组 UTF-8 原字节计算 SHA-256，按第一组查表。简中 7,783 项、英文 7,720 项全部一致。没有修改检查器或白名单。

## 复算

在仓库根目录用 PowerShell 运行。工具输出留在本机 `audit/reports/cbio_v21-pre-<轮次>.json`，上述五次原判的退出码均为 1。重新核查时如有新的差异，逐项查明后再判。

```powershell
foreach ($run in 'finalzh','finalen','nativezh','colden','nativeen') {
    python -B -X utf8 tools/check_logs_cbio.py --logs "docs/testing/v2.1/rc04-live/$run/logs" --round "v21-pre-$run" --out "audit/reports/cbio_v21-pre-$run.json"
}
```

各局 `receipt.json` 保留原始五份日志的 SHA-256。归档副本已检查本机路径、账户和标识符，行尾统一为 LF，清除行末空白。七张原图与本机图册摘要一致。[SHA256SUMS.txt](SHA256SUMS.txt) 按本目录相对路径记录归档文件摘要，清单自身除外。
