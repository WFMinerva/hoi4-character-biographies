# rc03 中英合一实机候选 · 2026-12-27

[任务卡](../../cards/008_中英字形与候选复建.md) · [本轮核准记录](acceptance.json) · [合并母稿与权限](../README.md) · [本机验收入口](../../../build/receipt-pack/README.md)

从上轮原工程合并源直接复建。最终 ZIP SHA-256 为 `c8280dbdd39b18d9cceff9410d9709b8d4bddb7880228902b2158e41a6d4dea6`。内外注册、根目录和旧档识别名沿用 v2.0，部署时须隔离。实机使用完整 ZIP。包中共有 101 件，工具另外生成的 payload 仅供原计划器比对 96 件脚本和词表。extras 为 2 件局部图标原件，另有 3 件注册及封面。稳定包输入规则及对应检查器未变。

### 文字和显示分开保存

母稿 3,755 组和补校、代判、勘误仍按原来工程路径查询。只在封装时由 `tools/receipt_display.py` 转换。keys.jsonl 内 zh_sha 和 en_sha 对应实际展开后的词条内容。发生字形处理时，另记 zh_source_sha 或 en_source_sha 指向母稿。display.jsonl 逐入口留变更前后摘要，直写正文另保留两份原值和具体行号。所有摘要均指 UTF-8。工程显示名及身份决定未改。

- 英语把缺字 Șșț、ạảấầậếễố 依次显示为 Şşţ、aaâââêêô。第 2601 篇的英文删去姓名后的汉字括注，保留 Osamu Shimomura 和经济学家身份。中文及 L005 母稿仍有下村治。合计 54 个单字调整和一处括注，影响 39 个入口。
- 简中所含捷克文字只将 Č、ř 显示为 C、r，涉及 24 个直写入口、39 处。对其他重音不作归一化处理。
- M020 第 3325 篇保留蒙古文全名 Өлзийтийн Бадрах。仅 MON_olziytrygyn_badrak_desc 简中用自绘字形 `£GFX_cbio_m020_04e8_texticon£лзийтийн Бадрах`，首字后无空格。对应 [局部声明](interface/cbio_m020_04e8.gfx) 和 [单字贴图](gfx/texticons/cbio_m020_04e8.dds)。改变字体、覆盖游戏文件或采用形近的其他字母均超出本次范围。

### 复建

从英文工作树根目录执行。无写入参数时只做内存重建。新目录才用第一条，已有验收目录用第二条。带原版检查时需要本机已核参考路径。离线恢复无需游戏。

```powershell
py -3.14 -B tools/receipt_display.py --apply
py -3.14 -B tools/receipt_display.py --verify --check-vanilla
py -3.14 -B tools/test_receipt_display.py
py -3.14 -B tools/receipt_fonts.py rc03 --save
```

程序从工程母稿复算 rc02，严格核摘要后应用本次授权。图标不在原版计划器的常规目录中，单独核查两条路径、来源哈希和贴图引用。英文与简中各查通用悬浮框和面板实际使用的字表，以原版 interface/core.gui 74–83 行、core.gfx 1182–1205 与 1765–1789 行、core_chinese.gfx 191–196 与 417–431 行为依据。字表检查不能代替游戏画面验收。

### 从备份恢复

使用 Git 530a0614d24924d13a6cfc14eb5e566b4a05b0a9、上轮 stage330.zip 及 recovery-rc03.zip。**不需要 rc02 恢复包、研究工作台或安装件。** stage330.zip 的 SHA-256 为 `8e00c0610c658e06834373a6d8448ada965ced3cf968a29c68dfd2dbe9a8165d`，本轮摘要在外部交接入口及同名 .sha256 记录。恢复包只含工程增量。原 3,755 组从 stage330 取回，再接 342 条新增稿与变体。原树 16 件既有工作也从 stage330 逐件验证恢复。

先核完整压缩包的外部摘要。若工程工具丢失，只将增量包内 tools/receipt_recovery.py 和 tools/receipt_recovery3.py 取到同一个空目录，命令中指向后者的实际路径。在保留原 Git 对象的仓库根目录运行下列命令，将摘要占位替换成验过的值。不要把整包覆盖到日用工作树。

```powershell
py -3.14 -B tools/receipt_recovery3.py --restore build/receipt-pack/recovery-rc03.zip --sha256 <已核对的增量包摘要> --stage330 build/en-recovery/stage330.zip
```

每次在 build/receipt-pack/ 下新建 restore-rc03- 开头的最小复建目录。验回 ZIP、清单、逐键表、原链和显示差异五项摘要，不生成安装、READY 或发布信号。封存旁证可从 recovery.json 中核对。实机与发行另行确认。
