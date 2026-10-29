# Dotfiles 审查报告

- 初审日期：2026-10-28（UTC）。
- 仓库：`/home/z/.dotfiles`；初审提交：`5ccf146`，初审起始工作区干净。
- 初审范围：仓库受版本管理的配置、脚本、包清单与说明文档；检查部署安全、功能正确性、配置间一致性与可恢复性。
- 初审方法：静态阅读、语法/结构检查、隔离临时目录中的最小复现，必要时核对本机依赖及官方资料。
- 初审影响：当时只新增本报告，没有部署配置、安装软件、重载桌面或服务、提交代码。
- 当前状态：11 项发现中，10 项已完成代码/文档修复；F07 按用户决定暂缓。53 项离线回归和 Neovim 隔离联网冷启动验证通过；F06 的真实图形认证验收未执行。真实 PAM 未部署。
- 实施依据：[P1 修复计划 v2](DOTFILES_P1_PLAN.md)。用户要求简化 F02 后以“go”授权实施，固定单份 `.bak` 取代每次独立备份目录。
- 后续实施依据：[剩余问题修复方案 v2](DOTFILES_REMAINING_PLAN.md)。用户在明确 F07 暂缓后以“go”授权剩余 6 项 P2 和 1 项 P3，2026-10-29 完成修复及下述验证；没有部署系统配置或提交代码。
- F06/F07 文档复核：Polkit 官方推荐通过用户服务启动；F07 的缺失结论限定本机 `hyprland 0.56.2-4`。最新 Git 版已集成会话 target 自动管理，方案已补充版本和 UWSM 适用条件，不应在这些环境中重复部署自定义 target。见方案第 3 节。
- F07 版本复核及用户决定：本机二进制为 `v0.56.2`（`efb50993780079460b0cbed1363e2166a2de1d9f`），未安装 UWSM 包且 PATH 中没有该命令；该版本支持显示环境导入，但不提供会话 target 自动管理。用户考虑到后续版本会接管此功能，决定暂不将 target 纳入仓库；当前本机文件和手动启停配置保留，旧版本冷部署缺口暂存，升级后再核对清理。此决定替代先前“纳入仓库”的建议，不标记为已修复。

## P1 修复交付

| 问题 | 结果 | 验证与影响 |
| --- | --- | --- |
| F01 | [详细翻译脚本](.local/bin/scripts/translate-detail.sh)使用固定命令和独立位置参数传递文本，补齐读取失败与子进程错误提示 | 注入、引号、多行输入与失败处理通过；用户脚本目录已链接到仓库，下次快捷键调用使用新代码 |
| F02 | [安装辅助函数](lib/install-links.sh)保留单份 `.bak`，已有备份（含悬空链接）时停止；正确链接跳过；移动禁止覆盖和目录嵌套 | 历史备份冲突、并发出现备份、文件/目录恢复、备份及建链失败通过；下次安装时使用新行为 |
| F03 | [安装入口](install.sh)跳过 PAM；[独立入口](system/install-pam.py)提供预览、显式应用与恢复，绑定已审阅指纹，保存原内容/权限/扩展属性并原子替换 | 文件事务、权限、指纹、备份损坏、失败注入、并发与恢复通过；本机 `/etc/pam.d` 未写入，认证策略源文件未修改 |

- 验证入口：`python3 -B -m unittest discover -s tests -v`，共 **38 项通过**；另有 Bash 语法、Python AST、文档本地引用及差异空白检查。
- 回归有效性：从 HEAD 提取旧翻译脚本和旧安装函数到临时目录，3 个相同回归方法检出 8 个失败子场景，0 个夹具错误；修复后同组用例通过。
- 测试通过真实 Bash 调用脚本，外部翻译/终端命令使用替身；PAM 测试对临时文件执行真实文件事务，并在指定操作处注入失败。没有把替身结果当成真实 Kitty 图形交互、网络翻译或 PAM 认证验收。
- 新增文件与修改均保留在工作区，未提交或推送。使用与恢复方式见 [README](README.md)和 [PAM 部署说明](docs/pam-deployment.md)。
- 根据用户后续反馈，安装入口在操作前说明范围，结束时分别报告配置部署完成、软件包未安装、PAM 未部署，并提供后续入口；移除了笼统的 `Done.`。相关隔离入口回归已更新。

## 剩余问题修复交付（2026-10-29）

| 问题 | 结果 | 验证与边界 |
| --- | --- | --- |
| F04 | 更新器用 pacman 查询两类显式包，区分合法空集合与错误；两类查询和排序成功后逐个原子发布，保留权限、跳过相同内容 | 查询/排序失败均保留两份原清单；发布失败明确报告已更新文件；两个文件并非跨文件掉电事务 |
| F11 | 安装器和更新器共用目录锁，安装前固定两份输入，hook 非阻塞跳过；失败或结束均不刷新源清单 | 官方安装、yay 自举及 AUR 事务触发更新器时输入仍完整；失败、中断、锁释放通过，未执行真实系统包事务 |
| F05 | Bash/Zsh 保留已有 socket，仅在缺省且 runtime 目录有效时设置 `$XDG_RUNTIME_DIR/ssh-agent.socket` | 两种 Shell 的继承、缺省、空值、缺失/相对/不存在 runtime 路径共 14 个子场景通过；未连接真实 agent |
| F06 | 裸程序命令改为 `systemctl --user start hyprpolkitagent.service`；沿用当前版本已有环境导入及会话管理 | Lua/命令回调检查通过；未启停服务，真实桌面图形认证待验收；F07 启停命令未改 |
| F08 | 声明四个 Mason LSP；README 给出 stylua/prettier 初始化命令及状态、重试入口；clang 工具继续由系统提供 | 空数据目录实际安装六个工具，四个 LSP 和系统 clangd 全部附加；三种格式化器显式执行成功，禁用 LSP fallback |
| F10 | 构建安装 12 个解析器并等待结果、更新已有解析器、刷新新目录的 runtime 缓存；补齐 JSONC/Shell 映射和一次性缺失提示 | 空目录下载编译、重复构建、解析器加载与高亮通过，JSONC 注释样例通过；失败及超时传播离线验证通过 |
| F09 | 修复 README 三处规范链接和适用范围表述；补齐安装状态与后续初始化说明 | 本地文档链接、入口回归和差异检查通过 |
| F07 | 用户决定暂缓纳入仓库 | 本机 target 和现有手动启停配置保留；旧版本冷部署缺口仍在，升级后再核对清理 |

- 离线入口：`python3 -B -m unittest discover -s tests -v`，**53 项通过，无跳过**；随后针对冷启动发现修正 Treesitter，并重跑其离线回归通过。新增测试覆盖真实目录锁、文件操作、Shell 环境，以及锁定插件的错误处理路径。
- 联网入口：`python3 -B tests/check_nvim_cold.py`，**通过**。复用与锁文件一致的本机插件源码，在全新的临时 XDG 数据/配置/缓存/状态目录和 npm 缓存中实际下载工具及编译解析器；模拟 Mason-LSPConfig 的交互式安装条件，其余安装、LSP、格式化和解析器执行均为真实调用。它不验证从网络获取 lazy.nvim 或插件源码，也不初始化日常 Neovim 数据目录。
- 冷启动初次暴露新建 parser 目录未被 runtime 缓存发现、`.sh` 未映射到 Bash parser 的问题；分别用最小复现及后续完整冷启动确认修复。JSONC 映射缺口由离线检查发现并修正。
- Bash/Zsh/Lua 语法、Python AST、README/报告/方案本地链接以及新增和修改文件的差异空白检查通过。软件包清单与插件锁文件未修改；hook 原调用接口保持兼容，无需为本轮脚本逻辑重新安装 hook。
- 没有运行完整 `install.sh`、真实 pacman/yay 安装、PAM 部署或桌面服务启停；联网验证仅使用并清理临时目录。源配置和脚本已通过现有用户目录链接供后续调用/启动读取，不能把“未运行安装器”理解为今后运行仍使用旧代码。
- 所有改动保留在工作区，未提交或推送。当前未完成的运行态检查是 F06 的图形认证；F07 是用户接受的暂缓项。

下文保留初审快照及原始证据，用于追溯；问题位置的行号对应初审提交 `5ccf146`，当前修复状态以上方交付记录为准。

## 优先处理顺序

1. F01：详细翻译的剪贴板命令注入。
2. F02、F03：安装备份覆盖、系统认证文件无保护写入。
3. F04、F11：包清单在失败和安装过程中被破坏。
4. F05–F08、F10：SSH、桌面会话及 Neovim 的功能与重建缺口。
5. F09：README 规范入口失效。

各项均附触发条件和证据；风险场景不等同于当前机器已经发生事故。

## 检查进度

| 范围 | 状态 | 证据与备注 |
| --- | --- | --- |
| 仓库规范、README、工作区基线 | 已检查 | 个人规范位于 `.codex/`；README 有 3 处失效引用 |
| 安装、备份、系统配置 | 已检查 | 备份覆盖已复现；PAM 部署缺少保护；SSH agent unit 校验通过 |
| Shell、SSH、tmux、包管理脚本 | 已检查 | 翻译、包清单、hook 交互及 SSH agent 问题已复现；tmux 只做静态审查 |
| Hyprland、壁纸、Waybar、通知与应用配置 | 已检查静态与隔离逻辑 | 壁纸映射和模拟事件合并通过；GTK 样式解析通过；真实桌面限制见末节 |
| Neovim、插件与外部依赖 | 已检查 | 空数据目录验证格式化器与解析器缺口；所用插件提交与锁文件一致 |
| 敏感信息、忽略规则与文档引用 | 已检查限定范围 | 没有发现非空凭据匹配；忽略规则改进另列建议；未扫描 Git 历史 |

## 已确认问题

P1 表示优先处理的安全/数据损失或关键功能风险；P2 表示通常功能缺陷；P3 表示低影响文档等问题。

### F01 · P1 · 详细翻译把剪贴板内容当作 Shell 代码执行

- 位置：`.local/bin/scripts/translate-detail.sh:6–8`；入口为 `.config/hypr/modules/keybindings.lua:119`。
- 触发：复制含命令替换、反引号或破坏引号结构的文本，按 `Alt+Shift+T`。
- 原因：`$text` 被拼入 `bash -c` 的命令字符串，子 Shell 会再次解析其中的代码。
- 影响：翻译来自网页、聊天或文件的文本时，文本能够以当前用户权限执行命令；普通引号也会导致翻译失败。
- 验证：在临时目录用 `wl-paste` 替身提供仅创建临时标记文件的命令替换，用 `kitty` 替身转发原脚本的 Bash 参数、`trans` 替身读取输入。运行原脚本后标记文件确实出现，退出码 0；没有打开终端或联网翻译。
- 建议：命令字符串保持常量，通过位置参数或标准输入传递文本，例如由子 Shell 使用 `"$1"`。验收时确认 `$()`、反引号、单双引号及多行文本均原样传给翻译程序，不产生额外命令执行。

### F02 · P1 · 安装备份会覆盖已有 `.bak`

- 位置：`install.sh:6–13`，尤其 `mv "$target" "$target.bak"`。
- 触发：目标已存在普通配置文件，同时存在先前的同名 `.bak`；例如第一次部署后应用重建了普通文件，再运行安装。
- 影响：前一次备份被静默覆盖，原始配置失去恢复副本。对目录，已有备份目录还可能令 `mv` 将目标嵌套移入其中，破坏统一的恢复路径。
- 验证：提取原 `backup()`，在临时目录创建内容不同的 `config` 和 `config.bak`；执行成功但旧备份内容消失，`.bak` 变成当前文件内容。
- 建议：为备份选择不冲突的名称，或遇到冲突明确停止；同时覆盖文件、目录、连续安装三类验收场景。

### F03 · P1 · 部署直接截断覆盖系统认证配置，没有备份和失败保护

- 位置：`install.sh:192–212`，尤其第 208–211 行；源文件 `system/pam.d/system-auth`。
- 触发：运行 README 指定的 `./install.sh` 并完成其 sudo 操作，就会将仓库 PAM 文件写入系统同名文件，和桌面配置一起部署。
- 影响：已有机器的认证定制被覆盖；`tee` 会先截断目标，中途失败可能留下不完整认证栈，影响引用它的登录、sudo 或锁屏。该段不使用前面的 `backup()`，也没有回滚副本。
- 证据：静态确认无内容比较、备份、临时文件验证或原子替换；脚本仅设 `set -e`，上游 `sed` 失败也可能被成功的 `tee` 掩盖。没有在真实 PAM 上执行复现；不声称当前机器已发生认证故障。
- 建议：将系统认证变更作为明确的独立部署步骤，先保留权限和原文件备份，验证候选内容与管道结果后原子替换，并提供恢复方法。验收应包含上游读取失败、写入中断及已有定制保留的情形。

### F04 · P2 · 包查询失败会清空清单并报告成功

- 位置：`.local/bin/scripts/update-packages.sh:3,10–15`；自动入口 `system/pacman.d/hooks/update-dotfiles-packages-list.hook:11`。
- 触发：`pacman -Qqen` 或 `yay -Qqem` 失败、程序不可用等。每次 pacman 事务均可能触发该路径。
- 原因：未启用 `pipefail`；管道最终 `sort` 成功掩盖查询失败，重定向在查询完成前已经截断受版本管理的清单。
- 验证：只将脚本的 `pkg_dir` 改指向临时目录，用分别退出 23 和 24 的查询替身运行；两份含内容的清单均变为 0 字节，脚本退出 0 并输出 `Done`。
- 建议：检查整个查询管道结果，先写临时文件，成功后替换目标；失败退出非零且保留原两份清单。仅添加 `pipefail` 仍无法避免重定向提前截断。

### F05 · P2 · Shell 启动时覆盖继承的 SSH agent socket

- 位置：`.zshenv:16`、`.bashrc:22`。
- 触发：通过 `ssh -A` 进入部署这些配置的机器，或者父进程已配置其他 agent。
- 影响：已有的 `SSH_AUTH_SOCK` 被无条件替换为本机 systemd agent 路径，转发的密钥不能继续供 git/ssh 使用；没有 `XDG_RUNTIME_DIR` 时还会指向 `/ssh-agent.socket`。
- 验证：以一个测试转发 socket 路径作为继承环境，分别加载原 `.zshenv` 和交互式 `.bashrc`；两者均被改成测试 runtime 目录下的 `ssh-agent.socket`，没有访问真实 agent。
- 建议：仅在未提供有效 socket 时设置本机默认值，保留 SSH 转发和其他 agent。验收覆盖本机新会话、转发会话与缺少 runtime 目录三种情况。

### F06 · P2 · Polkit 自启动使用包未提供的 PATH 命令

- 位置：`.config/hypr/modules/autostart.lua:15`。
- 证据：`command -v hyprpolkitagent` 无结果；`pacman -Ql hyprpolkitagent` 显示程序位于 `/usr/lib/hyprpolkitagent/hyprpolkitagent`，并提供 `hyprpolkitagent.service`，没有同名 `/usr/bin` 入口。
- 影响：这条自启动命令无法启动认证代理。已有 D-Bus 激活、服务启用状态或其他代理可能掩盖问题，故不据此断言当前所有图形提权都失败。
- 建议：使用包提供的用户服务启动方式，并确认服务可获得 Wayland 环境；官方推荐在自启动中执行 `systemctl --user start hyprpolkitagent`。[Hyprland 官方说明](https://wiki.hypr.land/Hypr-Ecosystem/hyprpolkitagent/)
- 验收：新桌面会话中代理实际启动，图形应用能够正常触发认证；本次未启动服务或触发提权。

### F07 · P2 · Hyprland 依赖未纳入仓库的会话 target

- 位置：`.config/hypr/modules/autostart.lua:24,28`；部署列表 `install.sh:120–129`。
- 证据：仓库 `.config/systemd/user/` 只跟踪 `ssh-agent.service`，没有 `hyprland-session.target`；本机却有独立的 `~/.config/systemd/user/hyprland-session.target`，包含与 `graphical-session.target` 的绑定和停止传播。
- 影响：当前机器靠仓库外文件工作，全新部署无法恢复这段会话生命周期管理。目标不存在时启动/停止命令失败，关会话时的 `&& sleep 0.1` 也会被跳过。
- 建议：将必要的用户 target 纳入部署，或统一改用实际提供的会话管理机制。验收应在没有本机残留用户 unit 的环境中完成登录/退出生命周期检查。

### F08 · P2 · Neovim 的 LSP 和格式化器依赖没有重建步骤

- 位置：`.config/nvim/lua/plugins/mason-lspconfig.lua:10`、`nvim-lspconfig.lua:53–98`、`conform.lua:8–51` 以及 `packages/`。
- 证据：配置启用 `lua_ls/jsonls/cssls/bashls`，格式化配置使用 `stylua/prettier`，但 Mason 调用 `setup({})`，锁定版本的默认 `ensure_installed` 为空；包清单也没有对应工具。实际本机的这些程序位于 `~/.local/share/nvim/mason/bin`，依赖已经存在的安装状态。
- 影响：仅部署仓库并安装插件，不能恢复这些语言服务和格式化能力。`clangd`/`clang-format` 由清单中的 clang 提供，不属于该缺口。
- 建议：声明必要工具的安装列表，或在 README 给出明确的一次性安装步骤；不要把 Mason 插件安装完成当成服务器已安装。验收应使用空 Mason 数据目录，并逐个确认 LSP 附加和格式化可用。
- 补充验证：使用独立 XDG 数据/缓存/状态目录、`nvim --headless -u NONE -i NONE` 和本机锁定版本插件，执行仓库 Conform 配置；`stylua`、`prettier` 的 `available=false`，`clang_format` 为 `true`。没有下载插件或执行格式化。

### F10 · P2 · Treesitter 仅更新已有解析器，首次部署不会安装所需解析器

- 位置：`.config/nvim/lua/plugins/nvim-treesitter.lua:4–20`。
- 触发：全新 Neovim 数据目录，打开系统未附带解析器的语言文件，例如 C++。
- 原因：配置只有 `build = ":TSUpdate"` 和 `setup()`，没有解析器安装列表；文件类型回调尝试启动高亮，失败便返回。锁定版本的 `update()` 过滤掉尚未安装的解析器。
- 验证：使用与锁文件相同提交的插件和空临时 XDG 目录，调用仓库配置与 `update():wait(2000)`，安装数前后都是 0；C++ 的 `get_parser()` 返回 nil 和无法创建解析器的错误信息，活动高亮器为 nil。测试没有下载或编译解析器。
- 建议：明确安装支持语言的解析器并保证安装完成后再启动高亮，或记录首次运行的 `TSInstall` 操作。官方锁定提交的说明将 setup、install 和 update 分为不同步骤。[nvim-treesitter 对应版本说明](https://raw.githubusercontent.com/nvim-treesitter/nvim-treesitter/4916d6592ede8c07973490d9322f187e07dfefac/README.md)
- 验收：空数据目录首次部署后，C++ 等声明支持的语言能建立解析器和高亮；缺依赖时报告可操作错误。

### F11 · P2 · 安装包时，自动快照 hook 会改写尚未读取的 AUR 安装清单

- 位置：`.local/bin/scripts/install-packages.sh:48–63`，配合 `system/pacman.d/hooks/update-dotfiles-packages-list.hook:2–11` 与 `update-packages.sh:10–13`。
- 触发：已运行配置部署、安装了 hook，再运行包安装脚本；当前已安装的 AUR 集合少于仓库期望集合，且本次官方包安装或 yay 自举实际产生了包事务。
- 原因：先安装官方包，事务结束后 hook 将当前机器的 AUR 快照写回 `packages/aur.txt`；安装脚本之后才打开这个路径，原期望安装的条目已经丢失。即使包查询全部成功也会发生，与 F04 的错误处理问题不同。
- 验证：在临时包目录预置一个官方包和一个 AUR 包，模拟官方包事务完成后 hook 将 AUR 清单刷新为空，使用已有 yay 的执行分支运行原安装逻辑；官方安装收到了预期条目，后续 AUR 安装收到空输入，脚本仍退出 0。这里只模拟 hook 的已确认文件写入行为，没有运行真实包事务。
- 建议：安装开始前固定两份输入快照，或在受控的恢复安装期间避免 hook 改写源清单，完成后再刷新实际状态。
- 验收：含新增 AUR 包的完整清单在安装流程中保持可用，传给 yay 的条目不随中间事务的机器状态缩减。

### F09 · P3 · README 的规范入口指向不存在的根目录文件

- 位置：`README.md:22,164`。
- 证据：全部受版本管理 Markdown 的本地链接检查发现 3 处失效引用：`agents/` 一处、`AGENTS.md` 两处；实际文件位于 `.codex/agents/` 和 `.codex/AGENTS.md`。
- 影响：按 README 查阅操作规范会进入不存在的位置。
- 建议：修正为实际路径；验收时所有本地链接均可解析，并核对链接文字表达的适用范围。

## 已排除的疑点与非缺陷说明

- **aria2 的 `${HOME}` 路径不是变量展开缺陷。** 官方手册明确对 `dir`、`input-file`、`save-session` 等选项支持该展开；本机关闭 RPC、DHT 并将输出路径限定到临时目录的检查退出 0。此检查不证明真实下载/RPC 已验收。[aria2 配置文件说明](https://aria2.github.io/manual/en/html/aria2c.html#aria2-conf)
- **不能仅凭包清单没有 gdb/playerctl/ripgrep 就断言缺依赖。** 本机包元数据显示它们分别由 debugedit、waybar、openai-codex 等传递依赖引入；这些上层包可由现有安装清单带入。
- **Conform 的 `lsp_fallback` 尚不是已失效参数。** 本机插件与锁文件提交一致，源码仍将其转换为 `lsp_format`；可择机更新写法，但不作为功能缺陷。
- **音量实体键用于亮度可能是用户偏好。** README 已明确列出这一映射，不能仅按键名认定绑定错误。

## 可选改进

- `.gitignore` 已保护 SSH 私钥与部分缓存，但对假想的 `.codex/auth.json`、`.codex/sessions/*.jsonl`、`.aws/credentials` 没有忽略规则。建议在复制/迁移个人配置前补上凭据和运行数据边界；当前这些路径没有被跟踪，本次未发现凭据泄露，不将其计为已确认漏洞。

## 验证与范围限制

### 实际执行的验证

| 检查 | 结果 | 证据边界 |
| --- | --- | --- |
| Git 基线与交付差异 | 通过 | 起始工作区干净；结束时仅新增 `DOTFILES_REVIEW.md`，已有受跟踪文件没有差异；未提交 |
| Bash / Zsh / Lua 语法 | 通过 | `bash -n` 10 个、`zsh -dfn` 5 个、`luac -p` 29 个文件；没有执行配置启动逻辑 |
| Python / JSON / JSONC / TOML / XML | 通过 | Python AST 1 个、JSON 3 个、移除注释后解析 JSONC 9 个、TOML 1 个、XML 1 个；不等同于应用语义校验 |
| INI 结构 | 通过 | Waypaper、Fcitx5 主配置和 profile，3 个文件 |
| SSH 配置 | 通过 | `ssh -G -F .ssh/config dotfiles-review.invalid` 退出 0，不连接远端、不输出解析后的个人配置 |
| systemd 用户 unit | 通过 | `systemd-analyze --user verify .config/systemd/user/ssh-agent.service`；首次在沙箱内受 socket 选项权限限制，按平台权限流程在沙箱外只读重试，退出 0 |
| Waybar / SwayNC CSS | 通过 | 分别用 GTK 3 / GTK 4 的 `CssProvider.load_from_path` 完整解析，错误列表均为空，没有打开窗口 |
| Waybar 与 Rofi 引用 | 通过 | Waybar 的 8 个模块、5 个顶层 CSS 导入、Rofi 主题的模板文件均存在 |
| 详细翻译、备份、包查询失败、SSH socket | 缺陷复现成功 | 对应 F01、F02、F04、F05；只使用临时文件与命令替身 |
| 包安装与 hook 交互 | 缺陷复现成功 | 对应 F11；模拟 hook 的已确认写入行为，不是真实 pacman 事务 |
| Neovim 空数据目录 | 缺陷复现成功 | 对应 F08、F10；使用现有插件代码，XDG 数据/缓存/状态/配置目录隔离到 `/tmp`，没有安装或更新依赖 |
| 壁纸映射 | 通过 | 4 个情形：`All` 与明确输出的优先级、拔出副屏、无匹配分配、重新接入 |
| 壁纸事件合并 | 通过 | Lua 模拟 timer/event API：连续启动/接入/拔出只恢复一次，后续接入再恢复一次；不证明真实 compositor 时序 |
| 壁纸本机资源与接口 | 通过限定检查 | 保存的两份预览文件与壁纸引擎目录存在；本机 Waypaper 2.9 的读取结果为展开后的 Path，调用接口与恢复脚本相符；没有终止或启动渲染器 |
| 配置链接 | 通过抽样检查 | Shell、tmux、Hyprland、Neovim、Waybar、Waypaper、aria2 和 SSH agent unit 的用户路径解析到仓库对应文件 |
| 包清单基本结构 | 通过 | 官方/AUR 两份清单无重复行；没有执行真实安装，也没有核查全部远端包的当前可用性 |
| Markdown 本地链接 | 发现 3 处失效 | 对应 F09，其余扫描到的本地链接存在 |
| 凭据模式扫描 | 未发现非空凭据匹配 | 113 个受跟踪文件中，私钥头和常见 token 格式无匹配；关键字匹配均为密码输入布尔选项或空 API key/password 字段 |

本机版本：Arch Linux；Bash 5.3.20、Zsh 5.9.2、Python 3.14.8、Lua 5.5.1、Neovim 0.12.6、Hyprland 0.56.2、Waypaper 2.9、aria2 1.37.0、tmux 3.8、systemd 262.1。Neovim 专项检查使用的 Treesitter、Mason-LSPConfig、Conform、LSPConfig 源码提交均与仓库锁文件一致。

临时证据保留在 `/tmp/dotfiles-review-92az6zcc`（前三项复现摘要和替身）、`/tmp/dotfiles-review-nvim-8v4elowl`（Neovim 检查脚本）、`/tmp/dotfiles-review-hooks-_q1sjfan`（包安装输入、替身和壁纸定时器检查）。这些路径不作为长期交付依赖，重启或临时目录清理后可能消失；关键证据已写入本报告。

### 未执行或不能据此断言的事项

- **真实桌面语义与交互**：当前工具进程没有 `HYPRLAND_INSTANCE_SIGNATURE`，`hyprctl configerrors` 未能连接；进一步查询也未取得可解析的实例列表。因此没有把 Hyprland 的 Lua 语法通过写成真实运行无错，也未检查快捷键操作、屏幕锁定、物理拔插、音频或多屏视觉效果。
- **真实部署与认证**：没有运行 `install.sh`、真实包安装/更新、PAM 认证、服务启停或桌面重载。PAM 结论来自实际写入代码，不是登录故障实验。systemd unit 校验通过不代表服务已启动或密钥已加载。
- **编辑器与 tmux 完整启动**：没有加载会自动联网安装依赖的完整用户启动配置；Neovim 仅加载专项检查所需模块，tmux 只做配置及插件加载逻辑的静态核对。没有验证调试器、Markdown 浏览器预览或会话恢复的完整交互。
- **其他配置语义**：Kitty、Rofi、Fcitx5、Zathura、Electron 标志和应用设置采用静态审查；Codex 配置只做 TOML 结构、路径与凭据边界检查，不代表全部产品字段兼容性经过验证。
- **额外工具**：未安装 ShellCheck；本机缺少 Python `jsonschema`，因此未运行 SwayNC JSON Schema 验证，仅完成 JSON 解析和配置阅读。
- **规范与文档**：规范文档核查了适用入口、任务所需正文与本地引用，没有对整套个人规范的设计做独立重写/评审。
- **安全结论范围**：没有扫描 Git 历史、仓库外凭据或真实剪贴板；模式扫描不能证明不存在所有形式的秘密信息。没有将个人硬件、代理和绝对路径偏好一律归为缺陷。

初审交付时 11 项发现均未修复。后续 P1 的授权、修改与验证结果已记录在本文顶部，其余问题继续保留。
