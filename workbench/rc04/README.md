# RC04 双语候选的复建和核对

[工程任务卡](../cards/010_RC04双语终稿合入.md) · [验包入口](../../build/rc04/READY.json) · [本机进度](../../build/rc04/进度.md) · [上轮恢复方法](../receipt/display/README.md)

2026-12-29，本轮以 RC03 的 101 个真实包成员为底本。ZIP 的 SHA-256 应为 `1feba1a2c36c0a01e4c18bb08663daedb545c837441020eb8af6e593354446f8`。登记名仍为 `china_bio_lite_v130i`，版本和目录沿用 2.0，隔离装入时使用整个 ZIP。工程工具不会启动游戏。

## 从干净检出复建

在仓库根目录用 Python 3.14 按顺序执行。前三条仅用于初次生成，已有对应产物时跳过生成，直接运行后三条。复建使用仓内的 v2.0 源码及双语母稿，无需本机验收记录、游戏安装或恢复包。

```powershell
py -3.14 -B tools/receipt_display.py --apply
py -3.14 -B tools/rc04.py --apply
py -3.14 -B tools/rc04_receipts.py --apply
py -3.14 -B tools/receipt_display.py --verify
py -3.14 -B tools/rc04.py --verify
py -3.14 -B tools/rc04_receipts.py
```

复核历史 RC04 时，以 `build/rc04/rc04/china_bio_v2.0.zip` 为准。日常构建双语发行版请走[默认发行入口](../../docs/UNIFIED_MAINTENANCE.md)，正式包名为 `china_bio_v2.1.zip`。构建时核对上方实测包摘要及随包清单。逐键检查在有本机 READY 时另核交接记录。其余链接中 `build/` 下的实机图册、日志和恢复包仅在原验收机留存。发布前按[工坊准备](发布准备.md)另核内层目录。

## 哪些文件是输入

[master.jsonl](master.jsonl) 逐篇登记中英母稿和精确键集合，共 3,732 条，含 8 篇本轮停撤指令。原 58 个停撤键中只恢复本轮明列的 8 键。其余 50 键的历史状态来自 RC03，包含五篇部分停用的情形。不得将同篇其他键扩入本轮。完整 3,755 篇状态查 [articles.jsonl](../../build/rc04/rc04/articles.jsonl)。

[source.json](source.json) 固定 RC03 四件、审计汇总、分流、本人裁决、五组回稿、母稿及第 5 篇禁用片段的校验数据。工程里只保留合入所需文本，理由、原始问答和查证资料留在原工作区。双语母稿用普通引号，段间换行解码后再由构建器统一写一次游戏转义。第 1504 篇保留原双换行。游戏内含姓名的六条合成值和六条两跳引用按原链展开。

从工程根运行。复建核心只需 Python 3.14 标准库、[rc04.py](../../tools/rc04.py)、本目录两份 JSON 输入及 build/receipt-pack/rc03 下的 china_bio_v2.0.zip、keys.jsonl、manifest.json、display.jsonl。已交件用 `--verify`，仅在空目标运行 `--apply`。目录已存在时工具拒绝覆盖。

```powershell
py -3.14 -B tools/rc04.py --verify
py -3.14 -B tools/rc04_receipts.py
```

[完整静态验收](../../tools/rc04_verify.py) 另需项目原工具、稳定包、RC03 工程表和本体参考，运行 `py -3.14 -B tools/rc04_verify.py "<本体参考目录>"`。其中的脚本对照从原稳定 ZIP 独立重建。[回放导入](../../tools/rc04_import.py) 仅供在本机具备原始 Y 和 Z 的情况下复核，传入二者的父目录及 `--lock build/rc04/approved.json`，默认只读。普通复建无需工作台。

## 字段和字形

对账首选 [current-keys.jsonl](../../build/rc04/current-keys.jsonl)。每个启用键有两语原始值摘要、展开正文摘要、母稿摘要、直接词条所在成员与行号。直接词条为转引时沿 chain 最后一键取全文。简中展开摘要沿用游戏转义，英文按解码后正文，均用 UTF-8。随包 [keys.jsonl](../../build/rc04/rc04/keys.jsonl) 沿用旧表结构，当前取 active、action、emitted_target、script_writes、master_sha、zh_sha、en_sha 和两个 *_value_sha。旧顶层 zh_source_sha、en_source_sha 以及旧案、审核标志只反映 RC03，旧母稿摘要分别有 20、22 项与当前不同。专用对账表已重算这两个字段，核验见 [controls.json](../../build/rc04/controls.json)。

[显示差异](../../build/rc04/rc04/display.jsonl) 按语言和入口记录，简中 27 条、英文 52 条。沿用 RC03 已测字体的罗马尼亚文与越南文映射、捷克字母处理、第 2601 篇英文括注处理及 M020 专用行内字形。第 998 篇两语将 ṣarrāf 显示为 sarrāf。第 1215 篇两处英文母稿为 Constanța，显示为 Constanţa。第 2295 篇仅中文显示 Ion C. Inculet，保留英文和母稿中的 Inculeţ。字体覆盖来自当前本体的两组定义，排版和可读性另查实机。

## 空目录恢复

有完整检出时优先使用上面的复建步骤。仅在恢复历史交件时使用以下方法。原 RC03 四件缺失时先按上轮恢复方法重建。核实外部保存的本轮恢复包摘要，把 [recovery-rc04.zip](../../build/rc04/recovery-rc04.zip) 放在 build/rc04 下，保留 tools/rc04_recovery.py。该脚本仅在 build/rc04 下的新目录提取白名单、复制四个已校验的上轮输入并复建。恢复包不含游戏、本体配置、旧 ZIP、工作台问答或账号资料。

```powershell
py -3.14 -B tools/rc04_recovery.py --restore <已核对的恢复包SHA256> --apply
```

以新目录的 verified.json 核对五个产物和本轮对账表。候选返修另开编号并重新登记范围，保留 RC04。
