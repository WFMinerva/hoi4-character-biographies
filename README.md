# Hearts of Iron IV Character Biographies

[![Steam Workshop](https://img.shields.io/badge/Steam-Workshop-1b2838?logo=steam&logoColor=white)](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636)

> 维护者请跳至文末「开发者入口」；仓库维护规则以中文文档为准。

A historical biography expansion mod for **Hearts of Iron IV**.

This project adds detailed historical biographies to characters that appear throughout the game, including national leaders, political advisors, army commanders, naval commanders, and other historically significant figures.

By hovering over a character portrait in the game, players can read a short biography and better understand who these people were and their historical background.

---

## Features

### Historical Character Biographies

The mod restores historical context behind the names shown in Hearts of Iron IV.

Instead of only displaying a portrait and name, characters now have:

- Historical identity
- Birth and death information where available
- Political career
- Military experience
- Historical background

The goal is not to rewrite history, but to provide additional context while preserving the original game experience.

---

## Character Biographies v2.2

Read **3,724 biographies in English or Simplified Chinese**. Set your game language, then hover over a leader, advisor or commander's portrait.

- [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636) subscribers already have the bilingual update. Enable one copy per playset.
- For a local installation, download **[china_bio_v2.2.zip](https://github.com/WFMinerva/hoi4-character-biographies/releases/download/v2.2-stable/china_bio_v2.2.zip)** from the [v2.2 release](https://github.com/WFMinerva/hoi4-character-biographies/releases/tag/v2.2-stable). The two GitHub source archives are for developers.
- The [legacy Full item](https://steamcommunity.com/sharedfiles/filedetails/?id=3762643540) keeps its existing files for ongoing campaigns. Finish those campaigns before switching.

### Installing the ZIP

The mod files keep the registered name **china_bio_lite_v130i** and version **2.0**. The new download retains the registration and installation paths used by existing saves. It contains **100 files** inside the mod folder and one registration file alongside it.

1. Back up your saves and close the game and launcher. If you already installed a local copy, move both `china_bio_v2.0.mod` and the entire `china_bio_v2.0/` folder out of your user `Hearts of Iron IV/mod/` directory. This prevents files from the previous version from carrying over.
2. Extract the ZIP into that `mod/` directory. Keep the folder and the .mod file side by side, with their original names.
3. Enable the local copy in your playset and disable the Workshop copy and older editions. Load a copy of an old save first and save to a new file. Some biographies are temporarily unavailable while their subjects are being identified.

SHA-256 of `china_bio_v2.2.zip` — `b03a5abda9d88d7db630180dcc6b1f3afb9df0c2e4c5ec5383ada03db20f38f0`

### Choosing coverage before a 1936 or 1939 start

Open **Custom Game Rules**, scroll down to **Character biographies → Biography coverage**, choose an option and click **Apply**.

![Biography coverage in Custom Game Rules](docs/workshop/rc04/rules-en.png)

- **Standard** is the default. It adds biographies to officers, ruling leaders whose identities are known and some successors.
- **Extended** also covers selected opposition leaders at the start of the campaign.
- **Stop scripted assignments** leaves scripted descriptions to other mods. Static advisor text and earlier save references can still appear.

### 中文安装说明

订阅[创意工坊](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636)或 [Paradox Mods](https://mods.paradoxplaza.com/mods/146603/Any) 的玩家沿用原订阅即可。手动安装请下载 [china_bio_v2.2.zip](https://github.com/WFMinerva/hoi4-character-biographies/releases/download/v2.2-stable/china_bio_v2.2.zip)。为兼容旧档，包内注册名和版本仍为 `china_bio_lite_v130i` 和 2.0。新版目录内有 100 个文件，另有一份外部注册文件。

1. 先备份存档，退出游戏和启动器。若已手动安装旧版，把原来的 `china_bio_v2.0.mod` 和整个 `china_bio_v2.0/` 文件夹一并移出用户的 `Hearts of Iron IV/mod/`。
2. 将新包解压到该目录。每个播放集只开一份，续档时先加载副本，再另存新档。原兼容版两份测试存档均可续玩，部分在审小传暂不显示。

ZIP 的 SHA-256 为 `b03a5abda9d88d7db630180dcc6b1f3afb9df0c2e4c5ec5383ada03db20f38f0`。

1936 或 1939 开局前，进入**自定义游戏规则**，向下找到**人物小传 → 人物小传范围**，选好后点**应用**。保留默认即可开玩。扩展档额外提供部分在野领袖的小传。希望由别的 MOD 写入介绍时，可选停止脚本写入。

![自定义游戏规则中的人物小传范围](docs/workshop/rc04/rules-zh.png)

---

## Design Principles

This project follows several principles:

- Do not change vanilla gameplay balance
- Do not alter country AI behavior
- Do not change national focus trees, events, or political systems
- Avoid unnecessary interference with original game mechanics
- Use historical sources whenever possible

The purpose is to enrich historical immersion, not replace the original game design.

---

## Sources

Biographical texts are compiled from publicly available historical references, including:

- Wikipedia and related historical databases
- Public biographies
- Historical reference materials

Important historical figures are checked carefully before inclusion.

---

## Compatibility

Version 2.1 targets Hearts of Iron IV 1.20.2.1 and supports English and Simplified Chinese. Back up old saves before testing an update. The mod uses separate file paths. Mods that write descriptions for the same characters can still replace each other's text.

---

## Author

Created by **HAPPYADONG**

Steam Workshop:

https://steamcommunity.com/profiles/76561198024627348

---

## Related Projects

Other Hearts of Iron IV projects:

- One-Click Navy Builder
- One-Click Sandbox Start

---

## For Maintainers / 开发者入口（中文）

本仓库的维护流程、事实源与红线以中文文档为准。新接手请按以下读链顺序阅读：

1. 根目录 [`AGENTS.md`](./AGENTS.md)——总入口：项目定位、任务路由、安全红线与权威文档指针。
2. [`docs/CURRENT_BASELINE.md`](./docs/CURRENT_BASELINE.md)——稳定版本与发布物唯一裁决点。
3. [合一版技术正本](docs/UNIFIED_MAINTENANCE.md)说明实际取源、规则与迁移。[人工裁定](docs/HUMAN_DECISIONS.md)和[机器台账](workbench/decisions/human_decisions.json)记录长期例外。
4. [`docs/maintenance/维护与重构标准流程_适配版.md`](./docs/maintenance/维护与重构标准流程_适配版.md)——三类任务通道（讨论与只读/小型变更/高风险变更）。
5. [`docs/KNOWN_RISKS.md`](./docs/KNOWN_RISKS.md)——高风险边界速查。
6. 按任务选读：工程/文本/故障手册、发布闸门等（见 `AGENTS.md` 权威文档指针节）。

### 快速上手

开局检查合并、验收和回退见[发布任务卡](workbench/cards/013_双语小传开局脚本实测与发布.md)。首次双语发行见[原任务卡](workbench/cards/011_v2.1双语转正.md)。稳定基准仍以本仓基准卡为准。

```powershell
git clone https://github.com/WFMinerva/hoi4-character-biographies.git
cd hoi4-character-biographies
python tools/report_baseline.py
python tools/plan_unified.py
# 配好原版参考后，在含合一源码的工作树中执行
python tools/self_test.py
python tools/audit_all.py
python tools/build_release.py
python tools/verify_build.py
```

- 工具使用 Python 3.12 或更新版本。本次发行使用 Windows Python 3.14.6（`1.3.1.zlib-ng`）。不同压缩库可能产出不同 ZIP。显式指定 `--version v2.2` 验包核对 101 件内容，无参 `python tools/verify_build.py` 另核[正式清单](audit/baselines/unified_v22_manifest.json)和 ZIP 摘要。核发行原件请比对[基准卡](docs/CURRENT_BASELINE.md)中的 SHA-256，不要用重建清单覆盖发行记录。
- 完整审计前按 [原版参考说明](reference/README.md) 配置游戏目录。下版先在隔离副本只读比较，见[升级步骤](docs/UNIFIED_MAINTENANCE.md)。清单和源码有差异时须按授权核查。
- 发布构建与工坊上传纪律见 [`docs/RELEASE_CHECKLIST.md`](./docs/RELEASE_CHECKLIST.md) 与 [`docs/WORKSHOP_UPLOAD.md`](./docs/WORKSHOP_UPLOAD.md)。

### 目录速览

| 路径 | 用途 |
| --- | --- |
| `src/unified_v22/`、`src/unified_v21/`、`src/unified/` | [开局脚本](src/unified_v22/AGENTS.md)和[双语来源](src/unified_v21/AGENTS.md)分代维护，[来源映射](audit/allowlists/unified_v22.json)逐项选择游戏文件 |
| `src/shared/` | 合一复用部分词表与缩略图，历史双包共用此目录 |
| `src/full_only/` | 历史全量版的动态覆盖，主线不包含 |
| `packaging/` | 合一版读取 unified 下的两份注册文件。lite 和 full 留作旧版复核 |
| `tools/` | 审计/构建/校验脚本（先读 `tools/AGENTS.md`） |
| `audit/` | 机器底库、基线 manifest、例外登记、报告 |
| `workbench/` | 人工工作台：待审/审定正文、裁定台账、对账底账、任务卡 |
| `docs/scaffold/` | 孵化脚手架：可迁移方法论与任务卡机制 |
| `docs/archive/` | 历史文档（只读追溯，不覆盖现行规则） |

### 开新任务

高风险任务中需要跨对话、跨多步骤推进或确有复杂决策需要持久交接的，按任务卡机制开工：读 [`docs/scaffold/任务卡机制说明.md`](./docs/scaffold/任务卡机制说明.md)，复制 [`workbench/templates/任务卡模板.md`](./workbench/templates/任务卡模板.md) 为 `workbench/cards/<NNN>_<任务名>.md`。普通讨论、只读检查与小型变更不建卡；高风险任务不建卡时，其需求门、方案门、验证与提交前独立复验仍必须执行。

> 提交与推送纪律：提交、合并、标签与发布须经机主明确授权；推送涉及外部写入，仅凭机主明确说出「推送」。
