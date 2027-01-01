# 钢四人物小传合一版维护手册

本页是合一版的技术正本，解释来源、写入机制和升级步骤。具体发行件、正式摘要和适配游戏版本以[基准卡](CURRENT_BASELINE.md)为准。人物裁定以[人工记录](HUMAN_DECISIONS.md)及[机器台账](../workbench/decisions/human_decisions.json)为准。开工读[根规则](../AGENTS.md)和[维护流程](maintenance/维护与重构标准流程_适配版.md)，再阅读 [unified_v22](../src/unified_v22/AGENTS.md)、[unified_v21](../src/unified_v21/AGENTS.md)、[unified](../src/unified/AGENTS.md)、[shared](../src/shared/AGENTS.md)、[full_only](../src/full_only/AGENTS.md) 和 [tools](../tools/AGENTS.md) 局部规则。

## 先判断要核哪一件事

|问题|从仓库根运行或查看|能够确认的范围|
|---|---|---|
|发行版是什么|全程使用 Python 3.12 或更高版本，运行 `python tools/report_baseline.py`|基准卡与对应登记，尚未读取实物|
|正式 ZIP 是否还原样|有发行原件时运行 `python tools/verify_build.py`|核当前源码、101 份成员、[正式清单](../audit/baselines/unified_v22_manifest.json)和 ZIP 整体摘要|
|本地重建内容是否等价|在独立副本运行 `python tools/build_release.py` 和 `python tools/verify_build.py --version v2.2`|核逐文件路径和内容。压缩实现不同可能改变 ZIP 摘要|
|想改哪些文件和词键|运行 `python tools/plan_unified.py`，参数见下文|比较游戏载荷，给出待复核差异|
|正式载荷是否与批准输入相符|按[原版参考说明](../reference/README.md)配置本机游戏，运行 `python tools/check_unified.py`|来源、字节、脚本结构、引用和原版路径等|
|玩家实际看到了什么|看[本次实测](testing/v2.2/README.md)和对应存档、截图、运行日志|仅对应装载、场景和日期。页面标题、订阅目录、启动器注册与实际加载另核|

`releases/` 是本地输出，检出源码未必有 ZIP。缺原件时记录缺口。复现构建在独立副本进行，保留旧包、旧存档和未提交资料。不要拿本机重建结果替代正式摘要。需要字节一致时，本次实测可复现的环境是 Windows 上的 CPython 3.14.6，`zlib.ZLIB_RUNTIME_VERSION` 为 `1.3.1.zlib-ng`。完整差异审计须保留 Git 历史和标签。

## 游戏文件从哪里来

[来源映射](../audit/allowlists/unified_v22.json)以游戏相对路径为键，每项有一个仓库文件和一条 SHA-256。打包按映射取文件。两个来源目录有同名文件时只取登记的一份。

|v2.2 输入|数量|维护位置|
|---|---:|---|
|复用的共享词表|21|[shared](../src/shared/)|
|复用的合一文件|7|[unified](../src/unified/) 中 5 份词表、游戏规则和七国脚本|
|沿用双语版|69|[unified_v21](../src/unified_v21/) 中 67 份词表和两个行内字形文件|
|本版专用|1|[unified_v22](../src/unified_v22/) 中的主脚本。只合并同作用域的重复日期和同一人物存在检查|
|非载荷成员|3|[缩略图](../src/shared/thumbnail.png)、[内层注册](../packaging/unified/descriptor.mod)、[外层注册](../packaging/unified/outer.mod)|

98 份载荷加缩略图和内层注册，共 100 个工坊文件。另有一份外层注册，ZIP 共 101 件。外部下载文件名为 `china_bio_v2.2.zip`，包内仍用 `china_bio_v2.0/` 与 `china_bio_v2.0.mod`。这样保留了既有的安装目录和旧存档识别信息。各层 AGENTS.md 均不入包。

历史兼容版取 shared，旧全量版取 shared 加 full_only。原双包的描述、编码基准和脚本审计继续用于追溯。旧全量版 7 份国家历史文件还保留在原处。合一版不取整棵旧人物目录，也不分发那些历史文件。需要复核历史来源时单独运行 `python tools/verify_initial_baseline.py`。它不检查合一发布包。

## 哪些岗位会读到小传

[三档规则](../src/unified/common/game_rules/cbx45_biographies.txt)的键为 `cbx45_mode`。三个选项共用静态词表。

|选择|写入行为|
|---|---|
|标准 SERVING|默认，为军官和可确认的执政领袖等补文，包括少量特定换届|
|扩展 CHECKED|另为部分可确认身份的在野党首预写。任职后才创建的角色仍可能缺文|
|停止脚本写入 KEEP|不执行本包的描述写入。顾问后缀、静态词和旧存档中原有描述仍可能显示，既有写入不会被撤销|

[主要脚本](../src/unified_v22/common/on_actions/cbx45_biographies.txt)有 1,724 处写入。开局 1,027 处军官和 694 处领袖入口限定 1936 年 1 月 1 日或 1939 年 8 月 14 日。另外两处在执政党变化时按阿尔巴尼亚、蒙疆各自的时间窗和条件检查。一处玻利维亚按日回调，只在托罗辞职旗标的限定天数内检查继任者。入口总数包含条件分支，不能当作一局实际显示人数。

[七国脚本](../src/unified/common/on_actions/cbx158_seven.txt)在开局处理 EGY 4、ISR 3、JOR 3、LEB 2、LIB 1、PAL 3、SYR 2，共 18 处。检查实际人名、原始国家、现有岗位和规则。关闭不同 DLC 时人口与归属可能改变。主脚本在关闭 Graveyard of Empires 时另查阿富汗和英属印度两名实际执政者，关闭 No Compromise, No Surrender 时另查顾祝同、张学良、马鸿宾三人的军职。不能根据人物键的前三个字母推定任职国。

词表检查按简中和英文分开。简中 87 份、7,782 键，英文 6 份、7,719 键。每种语言各有 1,285 个整值别名。另查姓名后接正文的混合引用，例如伊万诺娃的姓名从原版 `BUL_dimitrana_ivanova` 取用。顾问应区分明确的 desc、idea_token 对应的后缀、实际任用和悬停实拍，分别记证。

## 旧包复验与 RC04 来源

v2.1 从 [RC04](../workbench/rc04/README.md) 沿用已实测的字节。v2.2 沿用其双语文本和注册，见[实测与发布](../workbench/cards/013_双语小传开局脚本实测与发布.md)。正式构建只读仓库中的版本来源，不依赖本地 RC03、RC04、游戏安装或历史 ZIP。初期等义译审授权与本次发行裁定分别见[人工记录](HUMAN_DECISIONS.md)、[任务卡 010](../workbench/cards/010_RC04双语终稿合入.md)与[发行卡 011](../workbench/cards/011_v2.1双语转正.md)。每次重建都应检查两份注册与安装目录，不能从新下载文件名推算内部路径。

核 v2.1 时传 `--version v2.1`，使用[旧版来源映射](../audit/allowlists/unified_v21.json)和[正式清单](../audit/baselines/unified_v21_manifest.json)。核 v2.0 时分别给 `check_unified.py`、`plan_unified.py`、`build_release.py` 和 `verify_build.py` 传 `--version v2.0`。其 [95 件来源映射](../audit/allowlists/unified.json) 和 [98 件发行清单](../audit/baselines/unified_manifest.json) 保持原样。显式验包比较成员；正式旧包的整体 SHA-256 另与[基准卡](CURRENT_BASELINE.md)对照。安装前先移开同名旧文件，避免两个版本的文件混装。

## 升级时先做离线预览

先核真实根、分支、HEAD、稳定标签、暂存、未跟踪和其他工作树。改动在已核准基准的隔离副本进行。保留原来源映射与已发布的清单。在未改动的基准上可先做一次对照。

```powershell
python -B tools/plan_unified.py
python -B tools/plan_unified.py --check-vanilla --json
python -B tools/plan_unified.py --candidate "候选载荷目录" --json
```

- 不带候选目录时，读取映射指定的复用文件和当前专用来源目录中的游戏文件。若专用目录新放了一份复用文件的同路径替换，会列出来源变化。这个预览不会把它自动写进发行映射。
- `--candidate` 接受完整的独立游戏载荷根，直接含 common、localisation 和本版两件字形资源（gfx、interface）。只给若干改动文件会把未提供的文件列作删除。不要传 ZIP、整个仓库、包含描述或缩略图的分发目录。
- `--check-vanilla` 加查已配置的本体、散装与压缩 DLC 的路径，以及指定的本体姓名。`--json` 将文件来源、前后摘要、改动键和复核提示写到标准输出。退出码 0 表示比较范围内一致，1 表示有待核变化，2 表示输入或结构错误。任何结果都不授予放行。
- 已修改词表的旧稿优先从摘要相符的登记来源读取，必要时查本地正式 ZIP 对应成员。旧稿不可得时只报文件差异。该工具不检查未选中的历史源、注册文件和封面，也不替代全局别名、同人同岗、玩法语义或实机验收。

### 怎样复验开局脚本的两份离线候选

[任务卡 012](../workbench/cards/012_双语小传离线优化与回归.md)记录机主同意的改动和测量范围。日常构建仍按上面的来源映射取文件。复原目录对应 v2.1，轻量目录对应 v2.2。两个目录各装 98 份游戏载荷，均不含注册和封面。

1. 在独立检出运行 `python -B tools/offline_candidate.py`。它只读[岗位表及特殊脚本](../workbench/startup_v21.txt)，逐字节复原主脚本，再核轻量脚本的独立预期摘要。运行 `python -B tools/self_test.py` 会另用[有序语句树对照](../tools/test_offline_candidate.py)和十处故障注入验证变换。
2. 仅在 `build/offline-v21` 尚不存在时运行 `python -B tools/offline_candidate.py --apply`。已有两份完整载荷时直接核对。若中断留下不完整目录，保留原件，在新的隔离检出重做。
3. 运行 `python -B tools/plan_unified.py --version v2.1 --check-vanilla --candidate build/offline-v21/replay`，预期退出 0，零差异。路径末尾换成 `light` 时预期退出 1，只有 `common/on_actions/cbx45_biographies.txt` 变化。再以 `--version v2.2` 核对 `light`，必须为零差异。其他差异都要查明。遇到无效的 `HOI4_VANILLA_PATH` 时先修正该值，显式指定的路径优先于本机配置。`--require-vanilla` 和 `--skip-vanilla` 在日常审计中互斥。

表中 `@army` 与 `@navy` 后依次为实际所属、人物、正文键。`@ruling` 和 `@both` 另列党派组与意识形态，后者保留扩展档的在野分支。相邻、同国、同人的普通行才可以共用存在检查。其余脚本原样保留并中断合并，包括美菲麦克阿瑟互斥条件、伊朗王储的 DLC 条件和换届回调。不要由人物键前缀推定所属。登记与审批仍按下节办理。
- 合一专用的共享词条变更可在隔离副本按同路径准备替换。若确实需要修改共享源，先列旧双包影响。新增文件、撤出路径、转引目标及同键外溢逐项审查，检查来源映射使用的究竟是哪一份。

## 怎样从提案进入受审候选

1. 明确范围和验收。人物正文、姓名和史实须遵守人工裁定。科学家默认不写，留置项不得仅因别处有同文就补入。尼泊尔 Bhakti Thapa、哥斯达黎加 Lisandro Barillas 等旧稿的年代疑点留给编校。运行时同名人物还应分开看历史模板、动态实体、岗位和党派顺位。
2. 复核每项实际差异。现版 [check_unified.py](../tools/check_unified.py) 锁定已验收候选身份、规范化来源映射和三个脚本。锁定的是该批游戏输入，发行 ZIP 另有注册、封面和整包摘要。[整文件例外](../audit/allowlists/diff_exceptions.json) 分别登记 v2.0 的三个脚本、v2.1 的主脚本及两件字形资源、v2.2 的主脚本，只接受指定路径从缺失到整文件批准值的新增，不能沿用来批准后续修改。
3. 下次经授权迁移时，在隔离分支按审定候选更新对应版本的读取与构建逻辑、来源映射、精确文件变更登记及正反例，保留本版复验能力。需要脚本变化时另核旧值、新值和批准理由，复跑身份、规则及 DLC 反例。当前工具只承认已准入的合一版本，给构建命令编一个未来版本号不能完成升级。
4. 先运行 `python tools/self_test.py`，再运行 `python tools/audit_all.py --require-vanilla`。只有无本体的 CI 可选 `--skip-vanilla`。工具检查、实机观察、日志、机主验收和提交前独立复验分别记录，保留失败用例。根据变化复测两个剧本、三档手选、DLC、换届、同党争位和旧档的保存、退出再读。
5. `build_release.py --baseline` 是基准生成入口，会尝试构建发行包。合一清单不存在时可以生成，已有清单完全相同则保持原样，不同则拒绝覆盖。异常时保留证据并对照核准标签及发布原件，不删除清单来绕过失败。下版登记依转正授权独立安排。

## 发布与回退

主物品 [3736859636](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636) 沿用原兼容版入口。工坊标题、目录和内部识别名分别核验。内外注册的 name 为 `china_bio_lite_v130i`，曾因改名导致旧档报告缺少 MOD。回归要查真实启动器注册、实际加载清单和原档续玩。首次原位更新另查退出的 167 份旧人物文件和 7 份旧本地化是否残留。

旧全量版 [3762643540](https://steamcommunity.com/sharedfiles/filedetails/?id=3762643540) 保留原游戏内容和 433 个内层文件。页面说明、标题的获准调整与内容上传分开，保留旧内容标识。一个播放集只启用一份。回退先备份存档，原包无法撤销存档已有变化。外发、发布、页面维护及回退分别按当次授权，实际步骤见[发布检查](RELEASE_CHECKLIST.md)和[工坊流程](WORKSHOP_UPLOAD.md)。
