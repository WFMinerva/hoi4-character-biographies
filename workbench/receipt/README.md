# 中英合一审校候选的工程正本

当前双语候选为 [RC04](../rc04/README.md)。[RC03](display/README.md) 是复建输入，含字形处理和两件本地自绘资源，使用 `tools/receipt_display.py` 生成。下文记录此前的合并来源和冻结复建方法。

## rc02 冻结记录

2026-12-27。本目录与 `tools/receipt_*.py` 在英文执行树内共同定义候选，基于 Git 530a0614d24924d13a6cfc14eb5e566b4a05b0a9 及上一轮工程改动。本节对应 **rc02**，ZIP SHA-256 为 `3331dc334862fe79226a49af5485b719c7ed531319d5b92efe399fabe8940955`。与旧档有关的包名、内外注册、缩略图保持 v2.0。只向隔离环境提供，禁止覆盖现用包。正式发行输入及稳定基准仍按原工程维护。

## 决定与定位

[核准记录](acceptance.json)标明逐批权限和原件摘要。[案件](cases.jsonl)中 24 案由机主亲选，334 案由 AI 按原则判断，合计 308 改、18 留、7 撤、25 暂缓。三处补校经机主一并同意。工程清稿、十篇双语勘误、153 篇英文等义修正及规则说明由统筹按本轮权限核收。没有把代判、英译或新文登记为逐字人工通过。

从 [逐键路由](routes.jsonl) 按 key 取正文引用，对照 [正文库](entries.jsonl)。同一编号可有多个处理结果。work_only_ref 指向未挂接的另稿。表内英文为解码值，输出时只转义一次。简中保留原本地化写法。撤下、暂停按键生效，冻结 W 原视图由 [输入锁](source.json) 校验。恢复后无需访问研究工作台。

1. 按 [同文补校](supplements.jsonl) 逐一验证原摘要、句段位置、替换与新摘要，仅改 3619、412、2903 指定三个键的中英六处，不按全篇编号扩散。
2. 按 [七处实施差异](links.jsonl) 保留原转引和目标，显示目标的新稿。W 中锁定的旧值仍可按 w_ref 核对。另有六处两跳，保持中间键。姓名单列于 [names.jsonl](names.jsonl)，1738 两个标题同用一个英文名，1744 只改简中拼接首行，3731 另有简中姓名键。
3. 在与前两项互斥的有效键上，先核前稿双语摘要，再接 [3711 清稿](cleanup.jsonl)、[5 篇 14 键](corrections.jsonl)、[153 篇 328 键](english.jsonl)和[5 篇 15 键](holds.jsonl)。四批共 358 个不同入口。英文批的简中取原值。2225 以英文表达二十万美元，避免裸美元符。
4. 依旧包来源映射生成载荷。仅删四段专属小传赋值，共五处，旧 LIT 词表因两个入口全部停用而省去。rc02 仅在 rc01 基础上改英文规则词表 CBX45_CHECKED_DESC、CBX45_SERVING_DESC 的末句。严格核两份文件哈希及逐键结果。规则脚本、七国写入及注册不动。

## 复建和验收

在执行树根用项目 Python 运行。无参数写入开关时只在内存预检。全新输出目录用 `--apply`，已有目录用 `--verify`。已有包不会被覆盖。带 `--check-vanilla` 时需要已核的本机原版参考路径，会核对本体和 DLC 词键、姓名及路径。离线还原可以省略。

```powershell
py -3.14 -B tools/receipt_pack.py rc02
py -3.14 -B tools/receipt_pack.py rc02 --apply
py -3.14 -B tools/receipt_pack.py rc02 --verify --check-vanilla
py -3.14 -B tools/test_receipt_pack.py
py -3.14 -B tools/plan_unified.py --candidate build/receipt-pack/rc02/payload --check-vanilla --json
```

计划器和 v2.0 比较应报变化 50 改、2 增、1 减，返回码 1 表示存在差异，2 表示检查出错。正常出包时生成 ZIP、清单、逐键表、转引表与独立载荷目录，校验后再交接。后续新批以独立文件保留批准范围和前文指纹，先核键、原文和交叉覆盖，再登记新版本。保留所有已交包。旧版的冻结复建入口为 rc01。w01 和 draft01 仅供回放未收齐前的对校过程。

本轮另做的 W 原交接核验使用 `tools/receipt_import.py <封存目录> --verify`。逐批增量转换使用 `tools/receipt_amend.py <已核准文件> <SHA256>`，纯英文另加 `--english`。仅在收到明确核准后才可使用 `--apply` 落中间件到 build 目录。两项都不用于日常复建。

## 恢复

恢复需要仓库保留上述 Git 对象、原 stage330.zip 和本轮 recovery-rc02.zip。核外部登记的两个 SHA-256 后，从本轮增量包取 `tools/receipt_recovery.py` 在仓库根运行。脚本也可以从仓库外运行，当前目录须为该仓库根。增量包没有游戏、完整候选 ZIP、安装目录、研究工作台或原始私人材料。旧 16 份工作直接取前轮包，本轮 entries.delta.jsonl 存新增 342 条，和前轮 3,755 条重组成 4,097 条后验证原摘要。不能把增量包直接解到现用工程上。

```powershell
py -3.14 -B tools/receipt_recovery.py --restore build/receipt-pack/recovery-rc02.zip --sha256 <已核对的增量包摘要> --stage330 build/en-recovery/stage330.zip
```

每次恢复在 build/receipt-pack/ 下新建目录，逐项验证、新建最小环境、复建 rc02 并比对四件产物。原始记录和证据摘要在包内 recovery.json 和 build/receipt-pack 下。还原目录不置 READY，不会触发实机。需要完整旧审校工作台时另循 stage330 原恢复说明。

## 尚未转正

7,608 个登记入口中保留 7,550 个，47 暂缓，11 撤下。有效条目对应 3,728 个原编号，简中和英文各有 3,726 种正文。旧诊断外 3,759 个入口只供审校，逐键保留原风险与发行复核标志。重点看 1738 两标题、2601 英文夹注、1504 分段、长文、两跳转引与三档开关。2881 的身份和 3678 的既有非人物用途尚未解决。脚本与词表核对不能证明游戏显示、旧档效果或史实均正确。实机、独立验收和机主试玩另记。

[执行任务卡](../cards/007_中英合一实机候选.md) · [本机执行入口](../../build/receipt-pack/README.md)
