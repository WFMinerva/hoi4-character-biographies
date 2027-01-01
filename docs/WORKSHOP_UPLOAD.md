# Steam工坊上传流程

## 合一版单物品流程

v2.2 只更新 [Steam 主物品](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636)和 [Paradox Mods 原页](https://mods.paradoxplaza.com/mods/146603/Any)的文件与双语更新记录。原有标题、简介、插图、封面和可见范围保留。旧全量版 3762643540 冻结。下文 RC04 的标题和图片更新仅适用于当次发布。

两平台均取本版安装包内层 100 件，共 15,991,183 字节。P 社跨平台 ZIP 的根目录直接含 `descriptor.mod`。先核实测包、正式包、旧版留底与作者身份，原址提交一次。回执未明先查原请求和线上状态。发布后分别从 Steam 独立回下载、P 社原页下载，逐路径比较内容。另查本机实际订阅及启动器登记。保留 [v2.1 安装包](https://github.com/WFMinerva/hoi4-character-biographies/releases/tag/v2.1-stable)及原页第 17 版供回退。

[双语版 RC04 发布材料](../workbench/rc04/发布准备.md) 使用同一主物品。原稳定包与当时的 RC04 候选同名，按各自 SHA-256 和清单核对。下文旧版流程仅供追溯。

工坊标题和存档识别名分开。内外注册的 `name` 均须保留 `china_bio_lite_v130i`，`version` 为 `2.0`。真实旧档曾因更改内部名称而无法继续游戏。回下载后还需检查启动器生成的注册名称并从旧兼容版存档验证续玩。

RC04 只更新应用 `394360` 的主物品 `3736859636`。保留原两份 ZIP、[原主页面](STEAM_UNIFIED_BBCODE.txt)和[原更新记录](STEAM_UNIFIED_CHANGENOTE.txt)，另存发布前的线上标题、简介和独立封面。需要重新登录时由机主完成验证。

按 [Steamworks 的 SteamCmd 示例](https://partner.steamgames.com/doc/features/workshop/implementation#SteamCmd)和[发布字段表](../workbench/rc04/发布准备.md#发布字段)生成正式 VDF，随同一份内容更新提交英文标题 `Character Biographies`、[工坊封面](workshop/rc04/preview.jpg)、[完整双语简介](workshop/rc04/workshop-bbcode-with-images.txt)和[更新说明](workshop/rc04/changenote.txt)。核对 `description` 中的两张公开图片与[原件摘要](../workbench/rc04/发布准备.md#工坊简介与插图)，保留菜单路径和三档选项之间的插图。离线预检 VDF 不含简介。

1. 用同一修订构建并校验单包。VDF 指向仅含内层文件的全新目录，外部注册、说明、截图、工作台和旧文件均留在目录外。核应用 ID、物品 ID、标题、预览图、简介及更新记录。按当次授权发布，在实际页面复查原文、排版和图片。若需回退页面，按授权恢复备份的标题、简介和独立封面，分别核对。
2. 发布后分别核上传回执、线上内容标识、回下载的全部内层文件（旧 v2.0 为 97 件，双语版为 100 件）和启动器实载。检查原兼容版中的 167 份旧人物文件、7 份退出的本地化都未残留。若原位更新出错，先保护存档及证据，依授权把旧兼容版原包恢复到同一物品。
3. 旧全量版 `3762643540` 继续公开。本次保留其原有标题和简介。[旧版页面草稿](STEAM_LEGACY_FULL_BBCODE.txt)待另行授权。保持旧版内容标识和 433 份内件不变。不要提交第二份内容更新。

## 双语版发布记录

2026 年 12 月 29 日，主物品 [Character Biographies](https://steamcommunity.com/sharedfiles/filedetails/?id=3736859636) 更新为中英双语。22:44:58（北京时间）SteamCMD 确认上传，Manifest 从 `2234332159969782148` 变为 `5137532831139979948`。正文、预览图和[两处菜单实拍](../workbench/rc04/发布准备.md#工坊简介与插图)与 [673e32f](https://github.com/WFMinerva/hoi4-character-biographies/commit/673e32f81f2870dbfc7f885eaf8be29e034c3cb5) 中的素材一致。

独立回下载和订阅目录均为 100 件，合计 15,993,993 字节，逐件匹配 RC04 内层。旧兼容版退出的 174 个路径均未残留。旧全量版保持 Manifest `3548782764348536012` 与 433 个文件。实载、原兼容版续档和验收边界另见[本轮归档](testing/v2.1/README.md)。

GitHub v2.1 下载包原样沿用该次实测 ZIP，下载名改为 `china_bio_v2.1.zip`。未因 GitHub 发行再次上传工坊。两份注册与内部目录沿用 2.0，区分版本请核[整包摘要与文件清单](CURRENT_BASELINE.md)。

## 历史双包流程（仅供旧版追溯）

> 总入口：根目录`AGENTS.md`。本流程依据`F:\steamcmd\STEAMCMD_工坊上传指南.md`整理，该指南已在本机其他HOI4 MOD实测通过。
> 路径口径：文中 `F:\steamcmd` 为示例路径；实际操作在机主装有 steamcmd 的机器执行，路径以当时机器的实际安装目录为准（运行时确认，不写入共享文档）。

## 分工

- **AI负责做到登录前**：构建正式包、解压到独立暂存目录、逐文件哈希核对、生成VDF和changenote、核对物品ID与缩略图路径。
- **必须用户本人做**：使用账号`wendu1991`执行steamcmd命令并输入密码和Steam Guard验证码；密码和验证码不得写入命令、VDF、仓库或记忆。
- **上传后由AI收尾**：读取`<steamcmd目录>\logs\workshop_log.txt`，分别确认两个物品均出现`Upload finished ... : OK`，记录Manifest ID并更新仓库状态。
- AGENTS.md第11节禁令不变：AI不得自行上传工坊。

## 工坊物品ID

- 兼容版：`3736859636`
- 完整版：`3762643540`

更新已有物品时`publishedfileid`不变，订阅者自动收到更新。VDF采用版本化文件名：

- `F:\steamcmd\hoi4_china_bio_lite_<版本>.vdf`
- `F:\steamcmd\hoi4_china_bio_full_<版本>.vdf`

## 上传三步

### 1. 暂存内容

把MOD内容原样复制到暂存目录，目录名即MOD文件夹名：

```text
F:\steamcmd\workshop_content\<MOD目录名>\
    common\ events\ localisation\ ...(MOD实际内容)
    descriptor.mod
    thumbnail.png
```

上传前用`diff -r`确认暂存目录与`releases/`解压后的发布包逐文件一致。`descriptor.mod`里的`path=`行保留无妨，工坊会忽略。

### 2. 写VDF配置

每个版本一个VDF，放在`F:\steamcmd\`下（参考已有`hoi4_ocnb_workshop.vdf`格式）：

```text
"workshopitem"
{
	"appid"		"394360"
	"publishedfileid"		"<工坊物品ID>"
	"contentfolder"		"F:/steamcmd/workshop_content/<MOD目录名>"
	"previewfile"		"F:/steamcmd/workshop_content/<MOD目录名>/thumbnail.png"
	"changenote"		"<本次更新的变更说明>"
}
```

每次上传前更新`changenote`；changenote按`docs/RELEASE_CHECKLIST.md`“工坊发布文案”节的玩家版口径写。路径统一使用正斜杠，避免反斜杠转义。默认不在VDF中加入`title`或`description`，不修改工坊标题、简介和简介中的版本号；只有用户当次明确要求时才改。

### 3. 执行上传（用户本人操作）

同一账号拥有两个物品。准备完成后优先一次登录连续上传两项：

```powershell
F:\steamcmd\steamcmd.exe +login wendu1991 +workshop_build_item F:\steamcmd\hoi4_china_bio_lite_<版本>.vdf +workshop_build_item F:\steamcmd\hoi4_china_bio_full_<版本>.vdf +quit
```

- 密码和Steam Guard验证码由用户按提示输入。
- 必须看到兼容版`3736859636`和完整版`3762643540`各自的`Upload finished ... : OK`；只出现一个`OK`不算双版本上传完成。
- 若连续命令只执行了一项，使用同一账号单独重跑缺失项；本机通常会复用刚完成的登录验证。
- 最终以`F:\steamcmd\logs\workshop_log.txt`为准，不以终端窗口一闪而过或页面更新时间作为唯一证据。

## 默认文案边界

- 默认只更新文件内容、预览图和changenote。
- 工坊标题、简介、标签和简介版本号一律保持现状，除非用户在当前上传任务中明确要求修改。
- 如果用户明确要求修改简介，以`docs/STEAM_FULL_BBCODE.txt`、`docs/STEAM_LITE_BBCODE.txt`为底稿，修改前先展示精确差异。

## 2026-07-30实测记录

- v130e兼容版：物品`3736859636`，Manifest `5995984417193478401`，日志确认`OK`。
- v130e完整版：物品`3762643540`，Manifest `8131297658874109917`，日志确认`OK`。
- 两个暂存目录与正式ZIP内MOD目录逐文件哈希一致；两份VDF均未包含`title`或`description`。

## 2026-11-02 v130g实测记录

- 上传命令（本机路径）：`D:\steamcmd\steamcmd.exe +login wendu1991 +workshop_build_item D:\steamcmd\hoi4_china_bio_lite_v130g.vdf +workshop_build_item D:\steamcmd\hoi4_china_bio_full_v130g.vdf +quit`，机主本人执行（复用本机已缓存凭据）。
- v130g兼容版：物品`3736859636`，Manifest `4025348432515992234`，`workshop_log.txt` 记录 `Upload finished ... : OK`（11:27:26）。
- v130g完整版：物品`3762643540`，Manifest `2613996748925903739`，`workshop_log.txt` 记录 `Upload finished ... : OK`（11:27:45）。
- 上传前用户已手动实机确认（完整版 1936 开局，`error.log` 0 字节）；上传后转正 `v130g-stable`。
- 暂存目录与正式ZIP逐文件哈希一致；VDF 未包含 `title`/`description`，changenote 按玩家版口径。

## 2026-11-22 HOI4 1.20 test23

两版使用已核对的 test23 ZIP。兼容版物品 `3736859636` 显示上传 `OK`，Manifest `4306698535882921344`。完整版物品 `3762643540` 显示上传 `OK`，Manifest `5459731534021633536`。工坊页面待机主点验。[补录及证据](testing/hoi120-test23/README.md)

## 2026-12-18 v130i · HOI4 1.20.2.1

机主明确授权代理执行本轮测试、提交和工坊发布。使用提交 `f6c55f6` 对应的两份 ZIP，沿用各版工坊封面。两个原物品均于北京时间 12 月 18 日更新，未更改工坊标题、简介、标签或可见性。

| 工坊更新记录 | 物品 ID | 上传成功时间 | Manifest | SteamCMD 回下载 |
|---|---|---|---|---|
| [兼容版](https://steamcommunity.com/sharedfiles/filedetails/changelog/3736859636/?l=schinese) | `3736859636` | 22:30:45 | `4168753985939379341` | 264 份文件全部一致 |
| [全量版](https://steamcommunity.com/sharedfiles/filedetails/changelog/3762643540/?l=schinese) | `3762643540` | 22:31:07 | `3548782764348536012` | 433 份文件全部一致 |

上传和下载均收到 `OK`，两条公开更新说明与提交给工坊的文案一致。参见[日志摘录](testing/v130i-12021/upload-confirmed.txt)、[回执及目录摘要](testing/v130i-12021/upload-receipt.json)和[测试边界](testing/v130i-12021/README.md)。
