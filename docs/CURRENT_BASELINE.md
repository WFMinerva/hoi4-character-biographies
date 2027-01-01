# 当前基准卡

> 总入口：根目录`AGENTS.md`。本文件只裁决稳定版本、发布物、哈希、文件数和转正条件；当前工作状态与待办以 Git 与当前对话为准（`AGENTS.md` 自 2026-09-05 起不保存状态快照），人物语义裁定由`docs/HUMAN_DECISIONS.md`及其JSON台账维护。历史文档不得覆盖这些现行事实源。

## 版本状态

- 当前版本：v2.2
- [Character Biographies v2.2](https://github.com/WFMinerva/hoi4-character-biographies/releases/tag/v2.2-stable) 适配 HOI4 1.20.2.1（`0f3f565d9`）。机主授权本机隔离实测通过后免本人复测，仅限本次。[实机结果和例外](testing/v2.2/README.md) · [发布条件](../workbench/cards/013_双语小传开局脚本实测与发布.md)
- [china_bio_v2.2.zip](https://github.com/WFMinerva/hoi4-character-biographies/releases/download/v2.2-stable/china_bio_v2.2.zip) 共 5,344,918 字节，SHA-256 为 `b03a5abda9d88d7db630180dcc6b1f3afb9df0c2e4c5ec5383ada03db20f38f0`。[正式清单](../audit/baselines/unified_v22_manifest.json)共 101 件。[来源映射](../audit/allowlists/unified_v22.json)中的 98 件载荷仅开局主脚本与 v2.1 有异。
- Steam [3736859636](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636) 和 Paradox Mods [146603](https://mods.paradoxplaza.com/mods/146603/Any) 使用 100 个内件。外部注册 `china_bio_v2.0.mod` 仅随 GitHub 安装包分发。保留包内 `china_bio_v2.0/`、注册名 `china_bio_lite_v130i` 与版本 2.0。旧全量版 3762643540 冻结。[安装说明](../README.md#中文安装说明) · [发布核对](WORKSHOP_UPLOAD.md)

## 历史合一基准 v2.1

- 当时主线为 Character Biographies 中英双语版，稳定标签 [v2.1-stable](https://github.com/WFMinerva/hoi4-character-biographies/releases/tag/v2.1-stable)。适配 HOI4 1.20.2.1（`0f3f565d9`），测试剧本 1936、1939。
- 2026-12-29 机主授权依据代理实测将 RC04 转正，本次免本人复测。[五局实测和日志复核](testing/v2.1/rc04-live/README.md) · [订阅版与旧档补验](testing/v2.1/README.md) · [发行卡 011](../workbench/cards/011_v2.1双语转正.md)
- 安装包 [china_bio_v2.1.zip](https://github.com/WFMinerva/hoi4-character-biographies/releases/download/v2.1-stable/china_bio_v2.1.zip) 共 5,344,998 字节，SHA-256 为 `1feba1a2c36c0a01e4c18bb08663daedb545c837441020eb8af6e593354446f8`。与 RC04 实测 ZIP 逐字节相同。安装时先移出同名旧目录和外部注册，见[说明](../README.md#中文安装说明)。
- [正式清单](../audit/baselines/unified_v21_manifest.json)共有 101 件。外层 `china_bio_v2.0.mod` 和内层 `china_bio_v2.0/descriptor.mod` 沿用 `china_bio_lite_v130i` 和版本 2.0。内层 100 件中有 3 个脚本、93 份本地化、2 个行内字形文件、缩略图和描述文件。[来源映射](../audit/allowlists/unified_v21.json) · [构建与复验](UNIFIED_MAINTENANCE.md)
- [主物品 3736859636](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636) 已发布双语版，Manifest 为 `5137532831139979948`。回下载和订阅目录均与 100 个内件逐字节一致，见[发布记录](WORKSHOP_UPLOAD.md#双语版发布记录)。[旧全量版](https://steamcommunity.com/sharedfiles/filedetails/?id=3762643540)仍保留 v130i。每个播放集只开一份。

## 历史合一基准 v2.0

- 当时主线：钢四人物小传合一版，稳定标签 `v2.0-stable`，适配 HOI4 1.20.2.1（`0f3f565d9`），默认测试 1936、1939。
- 2026-12-23 机主使用最终候选直接进入 1936 利比里亚，确认“测试了，没问题”，授权转正、提交、合并、标签、推送、正式发布和两页更新。[实测与已知缺口](testing/v2.0-prep/README.md) · [任务与复验](../workbench/cards/005_合一发行准备.md)
- 正式包 `china_bio_v2.0.zip` 的 SHA-256 为 `9b199e4f79dee381be9f03eeeea6e502324d074b0a9cc4f65ce33eedb25bdacb`。外部注册一份，内部目录 `china_bio_v2.0` 共 97 件，含 3 个独立脚本、92 个本地化文件、缩略图和描述文件。注册名保留 `china_bio_lite_v130i`，版本号 2.0。
- [主物品 3736859636](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636) 沿用原兼容版入口。标准为默认选项，扩展与停止脚本写入由玩家手选。未覆盖原版同路径文件。同人物写入仍可能冲突，第三方专项留待后续更新。
- [旧全量版 3762643540](https://steamcommunity.com/sharedfiles/filedetails/?id=3762643540) 保留 v130i 原件并停止更新。同一播放集只开一份。下方双包基准仅供历史复验与回退。

## 历史双包基准 v130i

- 当时主线为纯人物小传双版本。
- 当前测试口径：1936、1939
- 稳定标签为 `v130i-stable`，对应 HOI4 1.20.2.1（`0f3f565d9`）。2026-12-18 机主明确批准转正，本次免除机主本人复测。依据为[代理完成的八轮实机对照](testing/v130i-12021/README.md)、[独立复验记录](../workbench/cards/004_HOI4_1.20.2.1双版适配.md)及[工坊上传和回下载回执](testing/v130i-12021/upload-receipt.json)。
- 本次直接采用已发布、回下载核验过的原始 ZIP。实测档案的授权说明反映发布当时的状态，随后批准的主线合并和稳定版转正见任务卡。机主免测授权仅适用于本次转正。

### 原兼容版基准

- 正式 ZIP：`china_bio_lite_v130i.zip`
- SHA-256：`e2b7de3dd51650de8dd224e738b4a77d77e2692e3d6cc9457a14920ce12f8f78`
- 内部目录：`china_bio_lite_v130i`
- 规范化文件数：265
- [工坊物品 `3736859636`](https://steamcommunity.com/sharedfiles/filedetails/changelog/3736859636/?l=schinese) 的 Manifest 为 `4168753985939379341`。2026-12-18 回下载的 264 个文件与 ZIP 内层逐字节一致。

### 原全量版基准

- 正式 ZIP：`china_bio_v130i.zip`
- SHA-256：`ae51060b33dcc0f9e9444212d2ec92cd592e9fdb43a495210e9028bffeb9709b`
- 内部目录：`china_bio_v130i`
- 规范化文件数：434
- [工坊物品 `3762643540`](https://steamcommunity.com/sharedfiles/filedetails/changelog/3762643540/?l=schinese) 的 Manifest 为 `3548782764348536012`。2026-12-18 回下载的 433 个文件与 ZIP 内层逐字节一致。

### 双包源码拆分证据

- 两包共同规范化路径 264 个。263 个游戏文件逐字节一致，剩余一个为版本描述文件 `descriptor.mod`。
- 兼容版 = `shared` + 兼容版打包元数据。
- 完整版 = `shared` + 169 个 `full_only` 脚本 + 完整版打包元数据。

## v130i 在 v130h 基础上的变更

- 以 1.20.2.1 原版为底重建 3 份共同人物脚本、14 份完整版动态脚本。目标文件原有 257 处小传挂接，随原版停用克利内斯库的一个 DLC 领袖身份，迁移其余 256 处。原正文仍用于其他有效身份。95 个本地化文件和七国 18 处受保护入口均未改动。
- 两版 1936、1939 均可开局。1936 错误日志为空。1939 的[日志检查原判](testing/v130i-12021/checker-summary.json)保留 FAIL，三组各 46 条，逐条核对后未发现新增报错。完整版与无 MOD 推进对照中，安东内斯库接任、军校将军生成与原版一致，两处小传均显示。
- 王权事件 `.6` 仅有静态证据。未穷举各国全部分支，未测关闭该 DLC、旧档、联机和第三方 MOD 组合。详见[测试清单](testing/v130i-12021/清单.md)。

## v130h 在 v130g 基础上的变更

- 适配 HOI4 1.20.0.0 和新版罗马尼亚 DLC，双版保留各自覆盖范围并收录 295 篇审定新稿或修订。完整版撤下 79 个旧事件覆盖，七国 18 条动态入口保持。
- 修复 test22 暴露的巴拉圭角色实例字段顺序和两条智利顾问键解析问题。两版可生成与 test23 工坊内容一致的正式包。参见[源码与发布证据](testing/hoi120-test23/README.md)。
- 西班牙无政府主义公社旧静态描述键在 1.20 原版与本版均无对应正文，test23 沿用自身挂载；界面未测。

## v130g在v130e基础上的变更

- 为 HOI4 1.19.4.1 全量重建完整版覆盖：以新版原版为底重建 206 个覆盖路径（重写 140 个 MOD 文件），除批准的 `desc`/姓名外与原版脚本 token 零差异；保留工坊 v130f 的 5 项已发布实质变化（`PHI` Laurel 顾问、`NSB_Poland` Karl Albrecht、`SEA_Japan` Laurel 8 处、两份本地化正文修正）。
- 修复 `GOE_Raj` 分治链：真纳/蒙巴顿 `desc` 归位各自 `.7` 块，尼赫鲁迁至 `.12`，甘地改由 shared 静态 `desc` 继承；旧 `.9` 不写任何人。
- 项目键人物 `desc` 821（v130e 为 822：甘地转静态继承后减 1）、非项目键动态 `desc` 56、七国保护 18。
- 日志白名单 89 条，逐条标注**仅适用 HOI4 1.19.4.1**；游戏升级后必须重新判定。
- 未新增正文批次，未改玩法、人物属性、角色 ID、国策/事件/决议逻辑。
- 证据：`docs/maintenance/2026-11-01_HOI4_1.19.4.1全量重建方案.md`、独立复检两轮 PASS、实机归档 `docs/testing/v130g-test2/`、开发版更新日志 `CHANGELOG.md`。

## v130e在v130d基础上的变更

- 修正`GER_victoria`身份错配：正文由威廉二世之妹维多利亚公主改为其独女维多利亚·路易丝；
- 正文经用户逐字审定；完整版1936德国女皇动态上台路径经用户实机确认显示正常；
- 兼容版包含修订正文，但按兼容优先定位不覆盖原版动态事件，因此不负责该路径的小传显示。

## v130d在v130c7基础上的变更

- 傅作义SHX政治顾问身份块补挂`SHX_fu_zuoyi_desc`（别名复用主键）；
- 溥仪MAN理论家顾问身份块补挂`MAN_aisin_gioro_puyi_desc`（复用主键）；
- 蒋有芬（SIK）、韩乙奴（XSM）经史料核实为真人，恢复中文名并新增审定小传；
- 完成6421条静态身份覆盖对账（workbench底账，零回归）。

## v130c7以来必须保留的专项修复

- 醍醐忠重人物小传正文修订；
- 晋系、蒙疆、满洲国36名占位人物姓名去汉化；
- 晋系顾问傅作义复用中国陆军将领傅作义正文；
- 完整版溥仪动态元帅`desc`修复；
- 完整版动态路径覆盖不得被兼容版同步操作误删。

## 历史基准

- v130h-stable 对应 HOI4 1.20.0.0，机主于 2026-11-22 实机确认。详见[当时的验收记录](testing/v130h-owner-1/README.md)和 [test23 工坊回执](testing/hoi120-test23/upload-receipt.json)，原包哈希见该标签的基准卡。
- v130g-stable：双包与 1.19.4.1 工坊回执见该 Git 标签和本文件历史。
- v130e-stable：双包 `china_bio_v130e.zip` / `china_bio_lite_v130e.zip`，见 git 标签与本文件历史；
- v130d-stable：见git标签与本文件历史；
- v130c7-stable：见git标签与`baseline_inputs/`原始包。

## 变更基准的条件

机主分别于 2026-12-29、2027-01-01 批准 v2.1、v2.2 按各自的实测材料免本人复测，范围见[双语包决定](HUMAN_DECISIONS.md)。后续版本仍按下列规则执行。

只有在用户完成实机测试并明确确认后，才允许：

1. 更新本文件；
2. 合并到`main`；
3. 创建新的`*-stable` Git tag；
4. 将新构建包视为后续底稿。
