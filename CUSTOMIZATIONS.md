# 目目协助定制修改清单（CUSTOMIZATIONS）

> 用途：记录本仓库相对上游 RustDesk 的全部定制，防止后续遗忘或上游同步时被冲掉。
> 安全红线：本文只写 Secret/Variable 变量名，绝不写入服务器域名/IP、Key、固定密码、JWT 等任何私密值。私密值只存 GitHub Secrets。
> 核对原则（2026-12-23 首次建立时逐项对照代码/workflow）：每项尽量给出文件+关键行/键值证据；找不到证据的标注「待核实」，不写成已完成。文档与代码不符时以代码为准改文档；代码与批准规格不符时单独列出，不擅自改代码。

## 1. 品牌

| 项 | 改了什么 | 文件/证据 | 为什么/注意事项 |
|---|---|---|---|
| 应用名「目目协助」 | 编译期变量 `RD_APP_NAME` 注入；`src/common.rs` 中 `apply_custom_env` 以 `option_env!("RD_APP_NAME")` 读取并写入 `APP_NAME` | `src/common.rs` 约 L2541-2554；`.github/workflows/flutter-build.yml` 各 job `env: RD_APP_NAME: ${{ vars.RD_APP_NAME }}`（注意：是 Variables 不是 Secrets） | 统一品牌名；变量未设时回退上游默认名 |
| 各平台显示名硬编码 | Android `android:label="目目协助"`、iOS `CFBundleDisplayName=目目协助`、macOS `PRODUCT_NAME = 目目协助`、Linux desktop `Name=目目协助`、Windows MSI `ProductName="目目协助"`、Sciter 窗口标题等 | `flutter/android/app/src/main/AndroidManifest.xml`、`flutter/ios/Runner/Info.plist`、`flutter/macos/Runner/Configs/AppInfo.xcconfig`、`res/rustdesk.desktop`、`res/msi/Package/Components/RustDesk.wxs`、`src/ui.rs` 等（代码搜索「目目协助」命中 17 文件） | 显示名不能只靠变量，各平台清单文件需硬编码；同步后逐个复查 |
| 内部名不改 | 内部包名、Bundle ID、进程名 `rustdesk.exe` 保持上游原样；进程名改名只做过评判、未决定 | 代码搜索未见进程名改名（待核实：评判结论无代码证据） | 改内部名牵连服务、注册表、升级路径，风险大；未决定前不要改 |
| 图标 | AG4 圆角图标全平台各尺寸；左上角 logo 全彩图；iOS 满版不透明；例外：mac 菜单栏、Android 通知为系统强制单色 | Actions 侧栏有 `Brand maintenance`、`icon-regen` 工作流（存在性已确认，具体文件/步骤待核实）；图标文件本体未逐个核对（待核实） | 单色例外是系统规范，不要试图改成彩色；同步可能覆盖图标资源 |
| 页脚 | 批准文案「由 目目协助 提供支持」 | 待核实：代码搜索该完整文案无命中；`src/lang/cn.rs` 仍为 `powered_by_me: "由 RustDesk 提供支持"`，靠 `src/lang.rs` 翻译层把 RustDesk 替换为 APP_NAME 后显示。实际渲染文案需实机确认 | 不要直接改 cn.rs 原文而不顾翻译层；以实机显示为准 |

## 2. 界面清理（去可见网址与 RustDesk 字样）

- 原则：用户可见的网址和 RustDesk 字样全部清除，覆盖移动/桌面/Sciter；翻译层兜底：`src/lang.rs` 约 L71-88 在 `translate` 中把 `RustDesk` 替换为 `APP_NAME`、把 `rustdesk.com`/`rustdesk` 字样替换掉（已核对）。
- 关于页隐私/网站整行删除、帮助卡/定价/下载链接清除、Android 通知名、MSI EULA/ARP 链接、Linux 包信息：待核实（本次未逐文件找到对应证据，不要视为已逐项确认；同步后重点复查这些位置）。
- 功能性链接保留：自有 API 控制台、OIDC、2FA、mac 系统设置、本地目录等功能入口不要误删（待核实：逐项证据未齐）。
- 内部不可见名保留：包名、Bundle ID、进程名、内部标识符等保留上游原样（见第 1 节）；清理时只动可见文案，避免误伤功能。

## 3. 服务器注入

- 注入方式：GitHub Secrets/Variables → workflow `env:` → 编译期 `option_env!` → `src/common.rs` 的 `apply_custom_env`（约 L2530-2620）写入默认/覆盖配置。证据：`flutter-build.yml` 顶部注释与各 job env 段；`src/common.rs` 中 `option_env!` 读取段。
- 变量名清单（只写名，不写值）：
  - Secrets：`RD_RENDEZVOUS_SERVER`、`RD_RELAY_SERVER`、`RD_API_SERVER`、`RD_PUBLIC_KEY`、`RD_PERMANENT_PASSWORD_SALT`、`RD_PERMANENT_PASSWORD_HASH`。
  - Variables：`RD_APP_NAME`。
  - workflow 内硬编码（非 Secret）：`RD_ALLOW_REMOTE_CONFIG_MODIFICATION=Y`、`RD_HIDE_CM=Y`、`RD_APPROVE_MODE=password`、`RD_VERIFICATION_METHOD=use-permanent-password`、`RD_EDITION`（standard/sos）。
  - `src/common.rs` 还读取：`RD_CUSTOM_RENDEZVOUS_SERVER`、`RD_RELAY_SERVER`、`RD_API_SERVER`、`RD_KEY`、`RD_PERMANENT_PASSWORD` 等（以代码为准，workflow 实际传入的以 `flutter-build.yml` env 段为准，两处命名不完全一致，改名时两边同步）。
- 固定密码：只存盐+哈希（`RD_PERMANENT_PASSWORD_SALT`/`RD_PERMANENT_PASSWORD_HASH`），不存明文；`src/common.rs` 中以 salt 计算校验。轮换见第 9 节。
- 允许远程改配置：`allow-remote-config-modification=Y`（`RD_ALLOW_REMOTE_CONFIG_MODIFICATION`）。
- 隐藏连接管理窗口配套：`hide_cm=Y`（`RD_HIDE_CM`）+ `approve-mode=password` + `verification-method=use-permanent-password`，三者配套，不要单独改。
- 服务器栏目可见值打码：待核实（本次未找到打码代码证据）。
- 更新检查关：默认 `enable-check-update=N`、`enable-auto-update=N`（`src/common.rs` DEFAULT_SETTINGS，已核对）。
- 会话后锁定默认开：待核实（`src/common.rs` 默认段未见 lock-after-session-end 键；代码搜索该键仅见 UI 读写，未见默认值注入证据，见第 10 节差异）。

## 4. 默认设置全套

机制：`src/common.rs` 约 L2565-2610 三层写入——DEFAULT_SETTINGS（默认层，本地优先、可开关）、LOCAL、DISPLAY 等；另有 OVERWRITE 强制覆盖层（如 `allow-remote-config-modification`、`hide_cm`、`approve-mode`、`verification-method` 等由注入值决定）。默认层原则：只给初始值，用户本地改后以本地为准。

已在 `src/common.rs` 核对到的默认键值（节选关键项）：

- `disable-clipboard=N`（禁用剪贴板关）、`enable-privacy-mode=N`（隐私关）、`enable-444=N`（4:4:4 关）、`enable-terminal-copy=Y`（终端复制开）、`enable-udp-punch=N`（见差异）、`enable-webrtc=N`（WebRTC 关）、`sync-clipboard-between-sessions=N`（会话间剪贴板同步关）、`view-style=adaptive`（适应窗口）、`image-quality=balanced`（平衡）、`codec-preference=auto`（编解码自动）、`enable-check-update=N`、`enable-auto-update=N`。
- 代码中另有清单外默认（以代码为准记录）：`enable-lan-discovery=N`、`enable-auto-disconnect=Y`+`auto-disconnect-timeout=30`、`enable-keep-awake=Y`、`enable-abr=Y`、`enable-directx-capture=Y`、`direct-server=N`、`allow-only-lan=N`、`remove-wallpaper=N` 等。
- 待核实（批准规格有、`src/common.rs` 默认段未找到证据）：静音开、会话后锁定开、滚轮反向关、交换左右键关、终端保持关、硬件编解码（标准开/SOS 关）。这些可能在其它层（Flutter 默认、hbb_common 子模块）实现，未逐项证实前不要写成已完成。
- 交换左右键读取回退修复（`src/ui_interface.rs`）：待核实（代码搜索 `swap-left-right-mouse` 命中 `src/ui_interface.rs` 等 13 文件，但回退逻辑未逐行核对）。
- 例外：RDP 共享无配置键（不写）；白名单不写默认。

## 5. 编译矩阵

- 入口：`.github/workflows/build-custom.yml`（Build Custom）一个 workflow 兼两版，`workflow_dispatch` 输入 `edition`（standard/sos）与 `tag`；`.github/workflows/build-sos.yml` 只是占位说明文件（已核对：内容为注释，真正的 SOS 由 build-custom 的 edition=sos 完成）。
- SOS 版：仅 Windows x86_64 EXE/MSI，tag `custom-sos`；`flutter-build.yml` 中 windows job 以 edition 条件门控，非 Windows job 在 sos 时跳过（已核对 `inputs.edition` 条件）。
- 标准版：tag `custom`；Win x64、mac 双架构（x86_64/aarch64，`macos-14`）、iOS 未签名 ipa、Android armv7/arm64/x86_64（universal 待核实：矩阵未见 universal 条目）、Linux x64/arm64 deb（矩阵另含 rpm 条目，是否产出待核实）。
- 禁用：Win32/ARM、riscv64、AppImage/Flatpak/Sciter/Web。证据：`flutter-build.yml` 中相关 matrix 条目 `if: false` 或 job 条件关闭（如 AppImage/Flatpak job 条件为假）；Sciter/Web 未在该 workflow 出现（待核实）。注意：禁用条目仍保留在 matrix 定义里，靠条件跳过，同步合并时不要误启用。
- 产物名：`mumuxiezhu-` / `mumuxiezhu-sos-` 前缀，由 `build-custom.yml` 的 `rename-assets` job 重命名 release 资产（已核对：按 edition 选前缀、跳过已带前缀者）。中文前缀会被 GitHub 剥掉，不要重试中文前缀。
- iOS ipa 打包：`flutter-build.yml` 有 `Build ipa`（`flutter build ipa --no-codesign`）及打包 `Payload` 为 `rustdesk-unsigned.ipa` 步骤（已核对）；iOS runner 实际为 `macos-26`（与清单写的 macos-14 不符，以代码为准）。

## 6. 构建修复

- MSI 中文名 codepage 936：`res/msi/Package/Package.wxs` 含 `Codepage="936"`（已核对）；app-name exe 拷贝步骤：待核实。
- Maven 谷歌镜像防 429：待核实（本次未找到证据）；规矩：不要加 `allprojects repositories`。
- `LIBCLANG_PATH`：`flutter-build.yml` Windows job 设 `LIBCLANG_PATH` 指向 LLVM bin（已核对）。
- 删微软 apt 源：`flutter-build.yml` Linux 步骤删除 `packages.microsoft.com` 的 apt 源文件（已核对）。
- iOS runner：实际固定 `macos-26`（见第 5 节差异）；mac 桌面为 `macos-14`。
- flutter-ci 权限修复但保持禁用：待核实（未核对该 workflow 当前状态）。
- `ci.yml` 有 push 触发（master 分支，paths-ignore 不含本文档）：所以文档类提交必须带 `[skip ci]`，否则会触发 CI。

## 7. 上游同步

- `.github/workflows/sync-upstream.yml`：cron `0 16 * * 6`（UTC 周六 16:00 = 北京时间周日 00:00，已核对），也可手动触发。
- 合并时保留本地 `.github/workflows` 全部文件：同步脚本先备份本地 workflows、合并上游后恢复（已核对脚本逻辑）；`GH_REPO` 修复：脚本中显式设置 `GH_REPO`（已核对）。
- 同步后触发两版：脚本依次 dispatch standard（tag custom）与 sos（tag custom-sos）（已核对；注意这与第 8 节「两版不并行」存在冲突风险，见差异）。
- 同步后必须复查是否被冲掉：`src/common.rs`（注入/默认）、`src/lang.rs`（翻译层）、图标资源、各平台显示名、默认设置、去链接清理；另加：`src/lang/cn.rs` 页脚、MSI codepage、workflow 矩阵门控。

## 8. 编译规矩（流程约定，无代码证据，属操作纪律）

- 编译中仓库保持 Public；全绿后立刻转 Private 并清 Actions 记录（转私有需 GitHub 二次验证，由账号持有人操作）。
- 两版不并行编译（注意第 7 节同步脚本会连续触发两版，需人工盯）。
- 非代码失败只 Re-run failed jobs；代码问题删产物记录后重建。
- 改代码前先清旧产物记录。
- 文档/非代码提交带 `[skip ci]`，不触发、不取消正在编的版本；不动 Secrets；不擅自转私有。

## 9. 待确认 / 未验证

- 各平台实装确认（品牌名、图标、页脚、去字样实际显示）。
- MSI 一次装到位。
- UDP 直连实际效果（且默认键值与规格有差异，见第 10 节）。
- shine002 改 ID。
- 配置台部署与陌生人编译。
- 固定密码轮换（只换 Secrets 中的盐+哈希，不写明文到任何文档）。
- API HTTPS。

## 10. 本次核对发现的差异（代码与清单/规格不符，未擅自改代码）

1. iOS runner 为 `macos-26`，不是清单写的 `macos-14`（mac 桌面才是 macos-14）。
2. SOS 没有独立 workflow：`build-sos.yml` 为占位文件，实际由 `build-custom.yml` 的 edition=sos 完成。
3. `RD_APP_NAME` 是 Variables 不是 Secrets；`RD_ALLOW_REMOTE_CONFIG_MODIFICATION`、`RD_HIDE_CM`、`RD_APPROVE_MODE`、`RD_VERIFICATION_METHOD` 在 workflow 硬编码，不是 Secrets。
4. `src/common.rs` 读取的变量名与 workflow 传入名不完全一致（如 `RD_KEY`/`RD_CUSTOM_RENDEZVOUS_SERVER`/`RD_PERMANENT_PASSWORD` 与 `RD_PUBLIC_KEY`/`RD_RENDEZVOUS_SERVER`/盐+哈希），以两处代码为准，改名需同步。
5. 页脚完整文案「由 目目协助 提供支持」代码中无直接命中，`cn.rs` 仍为上游文案、靠翻译层替换，待实机确认。
6. 默认设置：`enable-udp-punch=N` 与批准规格「UDP 开」不符；静音、会话后锁定、滚轮反向、交换左右键、终端保持、硬件编解码默认在 `src/common.rs` 未找到证据（待核实，可能在其它层）。
7. 默认设置代码含清单外项（自动断开 30、keep-awake、abr、directx、lan-discovery 关等），已按代码记录。
8. Android universal、Linux 是否产 rpm、Sciter/Web 禁用证据、服务器打码、Maven 镜像、flutter-ci 状态、图标逐尺寸、界面清理逐项：待核实。
9. 同步脚本连续触发两版，与「两版不并行」规矩冲突风险，需人工控制。
