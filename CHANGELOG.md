# Changelog

## v2.2 · 合并开局时重复的人物与日期检查（HOI4 1.20.2.1，2027-01-01）

- 保留 3,724 篇中英文小传、三档范围和存档识别名。已订阅的玩家沿用原订阅。手动更新先备份存档，移出同名旧目录及外层注册，再按[安装说明](README.md#中文安装说明)解压。每个播放集只开一份。
- 101 个成员中只有 `common/on_actions/cbx45_biographies.txt` 变化。合并 33 组相邻判断，减少 46 处人物存在检查和一层重复日期判断。脚本保留 1,724 个写入位置，七国另有 18 个。维护工具的加速数据见[离线对照](workbench/cards/012_双语小传离线优化与回归.md)，游戏表现见[实机记录](docs/testing/v2.2/README.md)。
- 旧档已写入的内容不会按新局规则重置。沿用[旧档逐岗记录](docs/testing/v2.1/legacy.csv)中的审稿与缺文限制，不恢复暂缓或撤下的键。第三方 MOD 改动同一角色时仍可能冲突。

## v2.1-stable · Character Biographies 中英双语版（HOI4 1.20.2.1，2026-12-29）

- 在游戏语言中选择英文或简体中文即可阅读 3,724 篇人物小传。开局前在自定义游戏规则里向下找到“人物小传”，可选标准、扩展、停止脚本写入。主物品 [3736859636](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636) 已更新，继续使用原订阅即可。
- 手动安装下载 [china_bio_v2.1.zip](https://github.com/WFMinerva/hoi4-character-biographies/releases/download/v2.1-stable/china_bio_v2.1.zip)。先备份存档、退出游戏和启动器。升级时将用户 `Hearts of Iron IV/mod/` 下原有的 `china_bio_v2.0.mod` 和整个 `china_bio_v2.0/` 目录移出，再解压到该目录。包内注册名和版本保留 `china_bio_lite_v130i` 和 2.0，每个播放集只开一份。新版内层 100 件，外层 1 件，ZIP 的 SHA-256 为 `1feba1a2c36c0a01e4c18bb08663daedb545c837441020eb8af6e593354446f8`。
- [原兼容版两份测试存档](docs/testing/v2.1/README.md)均可续玩。部分岗位沿用原版提示，1939 测试档中另有 7 位在审人物的小传暂不显示。布鲁姆、安东内斯库在旧档后续新增的领袖岗仍可能空白，其他岗位保留小传。建议先用副本试读，另存新档。旧全量版仍保留原件。
- 本次沿用[已发布的 RC04](docs/WORKSHOP_UPLOAD.md#双语版发布记录) 100 个内件，含 93 个本地化文件、3 个脚本、2 个字形资源、缩略图和描述文件。两语各有 7,548 个启用的小传键，脚本共 1,742 次写入。暂停 48 键、撤下 12 键。[发布前实测与日志复核](docs/testing/v2.1/rc04-live/README.md)和[发行卡](workbench/cards/011_v2.1双语转正.md)分别记录实测与转正依据。

## v2.0-stable · 钢四人物小传（HOI4 1.20.2.1，2026-12-23）

- 原兼容版旧档依赖 `china_bio_lite_v130i`。内外注册沿用该名称，页面标题使用《钢四人物小传》。
- 原兼容版物品作为新版本更新入口，旧全量版 v130i 保留原文件。合一包提供标准、扩展、停止脚本写入三档。标准档为默认，扩展档可以给部分在野领袖预写小传。停止写入后顾问词和旧档已有说明仍可显示。
- 只装载 3 份独立脚本和 92 份本地化。保留 70 份共享原件，增加或替换 25 份。七国合计 18 个入口，另有 5 个随 DLC 启用状态而异的人物补写条件。工坊发布时应检查原兼容版 174 个旧路径已退出。
- 旧全量版的部分新任领袖岗仍可能漏文。改写同一人物的第三方 MOD 可能互相覆盖说明。详见[本轮任务卡](workbench/cards/005_合一发行准备.md)。

## v130i-stable（HOI4 1.20.2.1，2026-12-18）

- 用新版原版重建 3 份共同人物文件和 14 份全量版动态脚本。同步英国空军部长、库尔德肖像、罗马尼亚人物及国策、事件、决议等变更。卡罗尔二世沿用新版姓名键。
- 本地化 95 份文件与 v130h 一致。随新版停用克利内斯库的一处 DLC 领袖身份，其余 256 个目标挂接均已迁移。军校决议里的巴尔布·珀勒亚努随原版移至第二个隐藏效果。七国 18 个受保护挂接不变。
- 336 份脚本通过原版比对。代理完成八轮实测，两版 1936、1939 均能开局，全量版实测安东内斯库接任和军校将军生成，两人均显示小传。1939 开局白名单检查仍报错，逐条比对无 MOD 对照后无新增。[实测及复验记录](docs/testing/v130i-12021/README.md)
- 机主明确批准转正，免除本次本人复测。以已发布的双版 ZIP 更新[稳定基准](docs/CURRENT_BASELINE.md)，工坊回下载的 697 个文件与 ZIP 内层完全一致。[工坊回执](docs/testing/v130i-12021/upload-receipt.json)

## v130h-stable（HOI4 1.20.0.0，2026-11-22）

- 补录已上传的 test23。双版包含 295 篇审定新稿或修订，完整版补齐新版罗马尼亚动态挂载并撤下 79 个旧事件覆盖。
- 修正巴拉圭人物实例字段顺序及智利两条顾问键解析错误。七国 18 条保护入口及印度分治专项保留。全量原版语义核对通过。
- 机主确认实机游玩后转正。1939、兼容版及 DLC 换人仍未覆盖。[实机与日志](docs/testing/v130h-owner-1/README.md) · [工坊回执](docs/testing/hoi120-test23/upload-receipt.json)

## v130g-stable（HOI4 1.19.4.1 全量重建，2026-11-02）

- 任务分支 `fix/hoi4-1.19.4.1-rebase`（比较基线 `4508aee`），已合并 `main`；2026-11-02 用户手动实测确认后上传 Steam 工坊并转正，标签 `v130g-stable`。
- 重建口径：以 HOI4 1.19.4.1 原版为底、以工坊 v130f 为人物叠加来源，重建 `src/` 140 个文件；完整版 206 个覆盖路径全部保留，`shared` 167 个人物文件全部核验（23 个漂移文件重建）。剔除获批 `desc`/姓名后，全部 TXT 与原版 token 零差异。
- 项目键人物 `desc` 821（较 v130e 的 822 减少 1：甘地改由 shared 静态 `desc` 继承）、非项目键动态 `desc` 56、七国保护 18，`check_rebuild_overlay.py errors=0`。
- 保留工坊 v130f 的 5 个已发布实质变化：`PHI` Laurel 顾问 `desc`、`NSB_Poland` Karl Albrecht、`SEA_Japan` Laurel 8 处、两份本地化正文修正（Karl Albrecht、Franz Ritter von Epp）。
- 修复 v130g-test1 暴露的 `GOE_Raj` 分治链错挂：真纳/蒙巴顿 `desc` 归位到各自 `.7` 块；尼赫鲁迁到新版 `.12`；甘地改为继承 shared 静态 `desc`；旧 `.9` 不写任何人。
- 新增工具：`rebuild_with_vanilla.py`（dry-run 优先、`--apply` 才写、`--restore` 逐文件哈希恢复）、`check_rebuild_overlay.py`、`check_rebuild_whitespace.py`；扩展 `verify_build.py`（支持测试/正式版本）、`check_diff_whitelist.py`（精确例外）、`self_test.py`（23 例）。
- 日志判读：按机主 2026-11-02 白名单裁定入库 89 条（A 组 41 + B 组 24 + 兼容版行号变体 10 + `GOE_Persia` 9 + 既有 5），逐条标注「仅适用 HOI4 1.19.4.1」；复跑 `check_logs_cbio` 1936/1939/交互及兼容版两轮全部 PASS。
- 证据分级：静态确认（`audit_all.py --require-vanilla --base 4508aee` 全绿；独立复检 PASS，含 `GOE_Raj` 分治链逐项）；实机确认（AI 代跑 1936/1939/交互，16 截图 + 7 组脱敏日志，归档 `docs/testing/v130g-test2/`）；**用户确认：2026-11-02 手动实测（完整版 1936 开局，`error.log` 0 字节）**。
- 正式包（`releases/`）：完整版 `china_bio_v130g.zip` SHA-256 `3bac28fd939da16f539172bd92adf9175ef189c714371fc1df731605ed205afa`；兼容版 `china_bio_lite_v130g.zip` SHA-256 `52de98ce748abd00d0e1d19f6415169776e159299a8125875647b3fa01f53edc`；两包均经 `verify_build.py --version v130g` 与语义 manifest（字节 `9b10f30e…`，语义 `af8cc612…`）逐字节核对。
- 工坊上传（2026-11-02 11:27，`workshop_log.txt` 两项 `OK`）：兼容版物品`3736859636` Manifest `4025348432515992234`；完整版物品`3762643540` Manifest `2613996748925903739`。
- 未做：自然焦点链全量实机回归、P0/P1 全人物矩阵、B 组无 MOD 等时长对照（机主裁定不做）。

## v130e-stable

- 核实原版`GER_victoria`为威廉二世独女维多利亚·路易丝（1892—1980）；旧正文误写为威廉二世之妹维多利亚公主（1866—1929）。
- `CBIO_GER_victoria_desc`已替换为用户逐字审定正文；主键、角色、事件、国策、特质和继位逻辑均未改变。
- 全量静态审计通过；本次正文未触发超长警告。
- 用户实机确认完整版1936德国女皇动态上台路径正常，人物上台后显示修订小传。
- 兼容版包含修订正文，但不覆盖该动态事件，因而不负责此路径的小传显示。
- 2026-07-30已上传Steam工坊：兼容版物品`3736859636`（Manifest `5995984417193478401`），完整版物品`3762643540`（Manifest `8131297658874109917`）。

## 审计闭环收尾（2026-07-28，非MOD内容变更）

- 修正`docs/HUMAN_DECISIONS.md`中仍把v130c7称为当前稳定基准的过期表述；活跃构建示例改为`<下一版本>`占位符。
- `check_snapshot.py`从版本前缀匹配改为精确接受`当前版本`或`当前版本-stable`，防止相似版本号蒙混过关。
- 人类/机器裁定台账改为双向核对条目编号和状态，并补录原先只存在于人类文档的3条长期裁定。
- `self_test.py`为Git差异白名单和原版语义比较器构造合成依赖，金丝雀覆盖全部日常检查器。
- MOD源码、构建产物与发布包内容零变化。

## 审计体系加固（2026-07-27，非MOD内容变更）

- 新增`tools/self_test.py`：金丝雀测试，经`CBIO_ROOT`把检查器重定向到合成fixture，验证9个用例（干净通过+注入故障必拦截）；`check_diff_whitelist`/`compare_with_vanilla`因依赖git历史和原版文件不在范围内。
- `check_human_decisions.py`新增台账parity检查：`human_decisions.json`的实体key与保护文件必须出现在`docs/HUMAN_DECISIONS.md`。
- 新增`tools/check_snapshot.py`：`AGENTS.md`快照版本与日期必须与基准卡一致，已接入日常审计。
- `audit_worktree.py`新增`--skip-vanilla`（仅供CI）；新增`.github/workflows/audit.yml`：push/PR时先跑self_test再跑日常审计。
- MOD源码零变化。

## 项目管理手册（2026-07-27，非MOD内容变更）

- 新增`docs/PROJECT_MANAGEMENT_PLAYBOOK.md`：可迁移的AI协作项目管理方法论，含新项目引导词、十条核心原则、仓库骨架模板和AGENTS.md填空骨架。

## 经验回填（2026-07-27，非MOD内容变更）

- 旧规范`docs/archive/PROJECT_RULES_FULL.md`差距核对：12条仍有效规则回填活跃文档——idea_token顾问显示路径、`POLITICS_*_DESC`路径、动态命令清单补全、"某人不显示"排查顺序、replace覆盖机制、版本兼容触发条件与覆盖四分类、日志关键词与debug归因、动态路径双重验证与P0—P3分级、写作素材细则、工坊文案双轨口径、核心UI本地化禁令（均进ENGINEERING/TEXT/RELEASE/KNOWN_RISKS对应章节）。
- 两个会话导出（2026-07-26/27）挖掘回填：部署后Codex自查日志分工、mod目录部署步骤、工坊上传SOP（新建`docs/WORKSHOP_UPLOAD.md`，含两个publishedfileid）、编辑工具丢BOM故障（INCIDENTS第11条）、difflib人名误配禁令、档3/待裁定区口径警告。
- `AGENTS.md`待办新增：v130d工坊上传；对账收尾加口径警告。
- MOD源码、构建产物与发布包内容零变化。

## 仓库整理（2026-07-27，非MOD内容变更）

- 根`AGENTS.md`升级为总入口：新增状态快照、当前待办、目录地图和推荐阅读顺序，原11节强制规则保留。
- 7份历史文档（两份HANDOFF、v130c7测试清单、迁移/验证报告3份、旧常驻规范PROJECT_RULES_FULL）归档至`docs/archive/`，原文未改。
- 两个v130c7工坊封面测试包移至`releases/archive/`。
- 活跃docs统一加入口指引行；新增`workbench/README.md`、`docs/archive/README.md`；`PACKAGE_CONTENTS.md`重写为快速索引。
- MOD源码、构建产物与发布包内容零变化。

## v130d-stable

- 傅作义 SHX 政治顾问身份块补挂`SHX_fu_zuoyi_desc`（别名复用主键）。
- 溥仪 MAN 理论家顾问身份块补挂`MAN_aisin_gioro_puyi_desc`（复用主键）。
- 完成6421条静态身份覆盖对账与档1裁定表（workbench）。
- 蒋有芬（SIK）、韩乙奴（XSM）经史料核实为真人并恢复中文名，小传经用户审定入包。
- 用户实机确认通过（1936剧本显示正常，error.log零报错），转为稳定基准。

## Codex维护仓库v2

- 保持v130c7双版本MOD源码不变。
- 加入v130a—v130b静态身份、动态路径、本地化与哈希审计底库。
- 加入国家显示位扫描表和最终入包清单模板。
- 增加工程维护、文本处理、典型故障和人工裁定手册。
- 把首次基线等价验证与日常审计分离。
- 增加diff白名单、`desc`层级、别名、文本残留及原版非小传语义检查。

## v130c7-stable

- 导入用户实机确认通过的v130c7双版本源码。
- 保留醍醐忠重修订、36名占位人物姓名去汉化、傅作义顾问正文复用与完整版溥仪动态元帅修复。
- 建立`shared + full_only`源码模型；未改变任何MOD文件内容。
