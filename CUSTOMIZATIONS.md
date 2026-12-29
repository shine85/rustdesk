# 目目协助定制修改清单（CUSTOMIZATIONS）

> 本文档只记录变量名、键名与机制，不写任何私密值（服务器地址、公钥、预置密码存储/盐等只存 GitHub Secrets）。

## 1. 品牌与图标

- 应用显示名由 `RD_APP_NAME`（GitHub Variables）传入，产物名前缀 `mumuxiezhu-` / `mumuxiezhu-sos-`。
- 页脚「由 目目协助 提供支持」：`powered_by_me` 翻译层覆盖——`src/lang.rs` 的 `translate`/`translate_locale` 将文案中的品牌名替换为应用名，`src/lang/cn.rs` 中 `powered_by_me` 原文不直接改。
- 图标与各平台显示名以仓库资源为准；上游同步后须复查（见第 7 节）。

## 2. 界面清理

- 去除上游官网/仓库链接与「关于」中的上游字样，保留连接页「自建服务器」入口。
- 服务器信息打码显示；具体以 Flutter 代码为准。

## 3. 服务器与权限注入

真实 `RD_*` 变量共 12 个（`.github/workflows/flutter-build.yml` env，已核对）：

`RD_ID_SERVER`、`RD_RELAY_SERVER`、`RD_API_SERVER`、`RD_KEY`、`RD_ALLOW_REMOTE_CONFIG_MODIFICATION`、`RD_ALLOW_HIDE_CM`、`RD_APPROVE_MODE`、`RD_VERIFICATION_METHOD`、`RD_PRESET_PASSWORD_STORAGE`、`RD_PRESET_SALT`、`RD_EDITION`、`RD_APP_NAME`。

- Secrets（不写值）：`RD_ID_SERVER`、`RD_RELAY_SERVER`、`RD_API_SERVER`、`RD_KEY`、`RD_PRESET_PASSWORD_STORAGE`、`RD_PRESET_SALT`。
- env 硬编码传入：`RD_ALLOW_REMOTE_CONFIG_MODIFICATION=Y`、`RD_ALLOW_HIDE_CM=Y`、`RD_APPROVE_MODE=password`、`RD_VERIFICATION_METHOD=use-permanent-password`。
- `RD_EDITION` 由 workflow 输入 `edition`（standard/sos）传入；`RD_APP_NAME` 来自 `vars.RD_APP_NAME`。
- `src/common.rs` `apply_custom_env` 读取以上变量注入 OVERWRITE 层；隐藏连接管理窗口 `hide_cm=Y`、批准模式为密码、验证方式为固定密码。

## 4. 默认设置（fei 批准规格，已逐项核对）

机制：`src/common.rs` `apply_custom_env`（约 L2579-2602）写入默认层——`DEFAULT_SETTINGS`（SETTINGS）、`DEFAULT_LOCAL_SETTINGS`（LOCAL）、`DEFAULT_DISPLAY_SETTINGS`（DISPLAY）。默认层优先级低于本地配置，装后可在 UI 开关。键名以 `libs/base/src/config/keys.rs` 与 UI 实际读取为准（下划线/连字符不可混）。

| 键 | 值 | 层 | 位置 |
|---|---|---|---|
| `disable_audio` | `Y` | DISPLAY | common.rs L2580 |
| `lock_after_session_end` | `Y` | SETTINGS + DISPLAY | L2579 / L2581 |
| `allow-terminal-clipboard-write` | `Y` | LOCAL | L2582 |
| `disable_clipboard` | `N` | DISPLAY | L2585 |
| `privacy_mode` | `N` | DISPLAY | L2585 |
| `i444` | `N` | DISPLAY | L2585 |
| `reverse_mouse_wheel` | `N` | DISPLAY | L2585 |
| `swap-left-right-mouse` | `N` | DISPLAY | L2585 |
| `terminal-persistent` | `N` | DISPLAY | L2585 |
| `enable-hwcodec` | 标准版 `Y` / SOS `N` | SETTINGS | L2598-2602，按 `RD_EDITION`/`edition` 分支（非 macOS 条件） |
| `enable-udp-punch` | `Y` | LOCAL | L2586 |
| `enable-webrtc` | `N` | LOCAL | L2586 |
| `allow-sync-clipboard-between-sessions` | `N` | LOCAL | L2586 |
| `view_style` | `adaptive` | DISPLAY | L2585 |
| `image_quality` | `balanced` | DISPLAY | L2585 |
| `codec-preference` | `auto` | DISPLAY | L2585 |
| `show_remote_cursor` | `N` | DISPLAY | L2585 |
| `enable-lan-discovery` | `N` | SETTINGS | L2584 |
| `enable-ipv6-punch` | `N` | LOCAL | L2586 |

此前已批准并保留的其余默认（照单全收）：`allow-auto-disconnect=Y` + `auto-disconnect-timeout=30`、`keep-awake-during-incoming-sessions=Y`、`keep-awake-during-outgoing-sessions=Y`、`enable-abr=Y`、`enable-directx-capture=Y`、`enable-tcp-punch=Y`、`direct-server=N`、`allow-auto-update=N`、`allow-remove-wallpaper=N` 等，以 L2584-L2586 代码为准。

例外不变：RDP 共享无配置键，不写；白名单不写默认。 **强制中继默认勾选（方案A，2026-12-26）**：`force-always-relay=Y` 写入 DISPLAY 默认层（common.rs，SOS 分支前，标准版与 SOS 均覆盖）；因 PeerConfig 播种清单不含该键，主仓库三处读取点做归一化回退——`ui_interface::get_peer_option`（Flutter/Sciter 菜单勾选）、`client::LoginConfigHandler::load_config`（会话连接与 Flutter session 选项）。新 peer 缺键、存量 peer 残留 `N` 均翻为 `Y`；用户手动取消时 `set_peer_option`/`set_option` 同时写入标记键 `force-always-relay-user-set=Y`，此后归一化不再翻回，取消可保持。不动 hbb_common 子模块。SOS 为被控端时该 outgoing 选项不影响入站。

**Y/N 语义（2026-12-24 全面审计）**：DISPLAY 层 `N` 会被播种进 `PeerConfig.options`。结构体 Bool 字段（show_remote_cursor、disable_clipboard、privacy_mode、terminal-persistent 等）与 `option2bool`（`enable-`/`allow-` 前缀 `!= "N"`，其余 `== "Y"`）判读正确；但会话内 toolbar 的通用分支原先以「非空即勾选」判读，会把 `N` 当真（swap-left-right-mouse 即此 bug，同类含 reverse_mouse_wheel、zoom-cursor、i444、displays-as-individual-windows、use-all-my-displays 等通用键）。已修：`src/client.rs` 的 `get_toggle_option`/`toggle_option` 通用分支将 `""` 与 `"N"` 均视为关；swap 另有特判（仅 `Y` 为开、关闭删键、`load_config` 清理已落盘 `N`）。默认设置页与会话 toolbar 两条路径现一致。

**品牌残留（同日审计）**：Flutter 界面无 `rustdesk.com`/`github.com/rustdesk` 链接；`powered_by_me` 经 `src/lang.rs` 翻译层替换为应用名。已去掉 `src/client.rs` 两处用户可见上游文档链接（X11 required、Wayland 登录屏）与 `res/rpm-flutter.spec` 的上游 URL/Vendor/描述。内部标识（包名、路径、服务名 `rustdesk`）保留，避免破坏升级与脚本。

## 5. 编译矩阵

- 入口：`.github/workflows/build-custom.yml`（Build Custom），`workflow_dispatch` 输入 `edition`（standard/sos）与 `release-tag`。
- 标准版：`edition=standard`，`release-tag=custom`。Windows x86_64（EXE/MSI）、macOS 双架构、iOS 未签名 ipa、Android、Linux x86_64/aarch64。
- SOS 版：`edition=sos`，`release-tag=custom-sos`，仅 Windows；标准版全绿前不触发 SOS，两版不并行。
- iOS runner：`macos-latest`（`flutter-build.yml` iOS job `os: macos-latest`，已核对；macOS 桌面为 `macos-26-intel`/`macos-26`）。
- Android 产出 universal APK（`apk-universal`，另有 arm64-v8a/armeabi-v7a/x86_64，已确认产出）。
- Linux 产出 deb 与 rpm（`--package deb,rpm,suse,archlinux`，rpm 已确认产出）。
- 禁用（`if: false`，已核对）：AppImage、Sciter（Windows/Linux）、Web（`if: False`）、flatpak、riscv64。
- 仓库保持 Public，不转 Private（见第 8 节）。

## 6. 构建修复

- Linux deb：`build.py` `generate_control_file` 以 `encoding="utf-8"` 写入 control 文件，`Maintainer: mumuxiezhu`（英文，避免 ascii 编码遇中文崩溃，且不出现上游品牌字样）。
- Windows MSI：`res/msi/Package/Fragments/AddRemoveProperties.wxs` 第 18 行注释原未闭合，吞至第 27 行 `<!--$ArpStart$-->` 造成 XML 注释内含 `--` 非法；已补 `-->` 闭合。
- MSI 中文名 codepage 936：`res/msi/Package/Package.wxs` 含 `Codepage="936"`。
- 文档/非代码提交带 `[skip ci]`，不动 Secrets。

## 7. 上游同步

- `.github/workflows/sync-upstream.yml` 定时/手动同步；合并时保留本地 `.github/workflows`，且强制删除上游带回的 `flutter-nightly.yml`/`flutter-tag.yml`。同步只合并，不自动触发编译。
- 自动公开发布已关闭：`flutter-nightly.yml`（定时）与 `flutter-tag.yml`（tag push）已删除；`fdroid.yml` 已去掉 tag push、只留手动。产物只走手动 `build-custom.yml`（AList 网盘直传），仓库保持 Public。
- 同步后复查：`src/common.rs`（注入/默认）、`src/lang.rs`（翻译层/页脚）、图标、各平台显示名、默认设置、去链接清理、MSI codepage、workflow 矩阵门控。

- 2026-12-28 已合并上游 8cf22665d（24 个提交）：工作流整目录保留本地版，flutter/lib/common.dart 冲突块取上游白名单通用化、定制默认设置保留，提交带 [skip ci] 未编译。

## 8. 编译规矩

- 两版不并行；非代码失败只 Re-run failed jobs；代码问题清旧产物记录后重建。
- 改代码前先清旧产物：旧 release 资产删除（tag 保留）、旧 Actions 记录删除。
- 仓库保持 Public，不转 Private（fei 拍板）：源码不含真实服务器/密码/密钥，产物只走AList 网盘，GitHub 不留客户端产物；源码无敏感信息。Actions 记录按需清理。

## 9. 待实机确认

- 各平台实装（品牌名、图标、页脚显示）、MSI 一次装到位、UDP 直连实际效果、API HTTPS、固定密码轮换（只换 Secrets，不写明文）。

## 产物去向（AList 网盘直传，覆盖此前 Release 描述）

- 各平台 job 编译后直接 通过 AList API（.github/scripts/alist.py，PUT /api/fs/put）上传到 AList 网盘 /天翼盘/目目/standard/<版本>/ 或 sos/<版本>/ 子目录，文件名 mumuxiezhu-/mumuxiezhu-sos- 前缀），GitHub 不留产物：不进 GitHub Release、不留客户端 Actions artifacts。
- AList 网盘同步凭据只存 Secret `ALIST_USERNAME/ALIST_PASSWORD/ALIST_BASE_URL/ALIST_REMOTE_DIR`（不写值）；日志不打印 token/密码/IP。上传或 上传后按文件大小校验失败则 job 标红。
- 旧流程 Release 资产用手动 workflow `alist-transfer.yml`（tag=custom/custom-sos）转移到AList 网盘并验证后删除 GitHub 资产，tag 保留。
- Android universal（standard 版）：三架构 job 除各自 apk 直传 `standard/` 外，把 `liblibrustdesk.so` 传AList 网盘临时目录 `standard/.tmp-universal/<arch>/`（arch=aarch64/armv7/x86_64）；universal job 从AList 网盘临时目录 AList API 拉回三架构 .so 打包合一包，改名 `mumuxiezhu-` 前缀直传 `standard/`，验证后删除临时目录的 .so（目录保留）。GitHub Release/artifacts 不留客户端产物和 .so；凭据只用 Secrets `ALIST_USERNAME`/`ALIST_PASSWORD`/`ALIST_BASE_URL`/`ALIST_REMOTE_DIR`（专用 CI 用户 ci-rustdesk，base path /天翼盘/目目，只给创建/上传、删除、重命名、移动；日志不打印任何凭据）。AList 需 v3.70.0+（旧版 189CloudPC 驱动日期解析 bug 会使列表/校验失败）；AList 升级迁移到角色权限模型后，须确认 ci-rustdesk 所属角色仍含上述四项权限（2026-12-29 迁移曾清空权限致 mkdir 403，已恢复）；新版角色模型下 API 路径为绝对路径，`ALIST_REMOTE_DIR` 须为 `/天翼盘/目目`（旧版相对 base path 的 `/` 会 403）。
- 产物保留：同版本只保留最新（同名覆盖）；版本升级后保留最后一份旧版 + 最新版，即AList 网盘 `standard/` 和 `sos/` 各自最多留两个版本。`build-custom.yml` 收尾 job `prune-alist`（needs build，全部平台含 universal 上传完才跑，避免并行 job 互删）列对应目录文件，按版本子目录保留最新两个版本、删除更旧版本目录（旧扁平文件按文件名版本号一并清理）；不删 .tmp-universal（含 `standard/.tmp-universal/` 临时目录处理逻辑）。
