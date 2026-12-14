# Arch Linux 个人 dotfiles

这套配置用于 Arch Linux 的 Hyprland / Wayland 桌面。登录后，Kitty 会连接到 tmux 的 `main` 会话。在 Zsh 里用 `ff` 找文件、`ft` 搜代码，再按回车进入 Neovim。仓库固定放在 `~/.dotfiles`，大部分设置通过符号链接生效。

[新机部署](#新机部署) · [首次启动](#首次启动) · [终端工具](#终端工具) · [虚拟机与容器](#虚拟机与容器) · [Neovim](#neovim-首次初始化) · [状态栏](#tmux-和-neovim-状态栏) · [快捷键](#快捷键清单) · [配置位置](#配置在哪里) · [维护与恢复](#维护与恢复) · [测试](#测试)

| 想做什么 | 从这里开始 |
| --- | --- |
| 在新电脑上恢复环境 | [核对机器差异](#先核对这台机器的设置)，再[选择安装方式](#选择安装方式) |
| 已有配置，想试用搜索和预览 | 在 Zsh 里运行 `cd ~/.dotfiles`，然后执行 `ff fzf.zsh`，按 `Ctrl+/` 隐藏或恢复预览 |
| 在隔离环境中测试程序 | [Firejail 沙箱](docs/sandbox.md) · 默认离线，按需组合桌面、文件交换、公网、局域网和实验组 |
| 切换窗口或调试代码 | [Hyprland](#hyprland) · [tmux](#tmux) · [Neovim](#neovim) · [Fcitx5](#fcitx5) |
| 换机后命令缺失、会话或壁纸没有恢复 | [终端排障](#终端排障) · [桌面会话与壁纸排障](#桌面会话与壁纸排障) |

## 新机部署

在已安装 Arch Linux 的机器上，用日常登录用户执行。准备好 Git、sudo 和网络连接。已有检出时跳过克隆，仓库内的命令均从 `~/.dotfiles` 运行。

```sh
git clone https://github.com/Seeking-Z/.dotfiles.git "$HOME/.dotfiles"
cd "$HOME/.dotfiles"
```

### 先核对这台机器的设置

旧版迁移时，如果 `~/.codex/config.toml` 仍链接到仓库，拉取更新前请先把配置内容复制到仓库外。更新后用保存的普通文件替换失效的软链接。

| 项目 | 迁移前检查 |
| --- | --- |
| 软件包与显卡 | [官方仓库包](packages/pacman.txt)和[外国包](packages/aur.txt)记录原机显式安装的软件。核对内核、引导器、显卡驱动和虚拟化组件。非 NVIDIA 机器还要检查[显卡环境变量](.config/hypr/modules/environment_variables.lua)。 |
| 显示器与壁纸 | [屏幕布局](.config/hypr/modules/monitors.lua)为左侧旋转的 `HDMI-A-1`（1080p 60 Hz）和右侧 `eDP-1`（1080p 144 Hz）。按目标机调整输出名、刷新率与坐标。[Waypaper](.config/waypaper/config.ini)引用本机 Steam Workshop 素材，图片和动画需另行准备。 |
| 代理与网络 | [交互式 Bash](.bashrc)、[Zsh 环境](.zshenv)、[快捷翻译](.local/bin/scripts/translate.sh)和[详细翻译](.local/bin/scripts/translate-detail.sh)使用 `127.0.0.1:10808`。首次下载插件前确认代理可用，或按本机网络修改这些设置。 |
| 身份与个人配置 | 检查 [Git 身份](.gitconfig)、[SSH 主机与密钥路径](.ssh/config)和 [Codex 工作约定](.codex/AGENTS.md)。SSH 私钥需单独准备。Codex 设置由本机的 `~/.codex/config.toml` 管理。 |
| 已有文件 | 先查看 `~/.config`、`~/.ssh/config`、`~/.codex` 和 `~/.agents` 下已有内容。安装器会备份需要替换的普通文件和目录，已有的配置链接若指向其他位置，安装器会直接替换链接。[查看恢复方法](#部署中断或需要还原) |

### 选择安装方式

两个安装脚本都要求普通用户身份。配置部署需要能访问用户级 systemd，脚本会在安装系统组件时按需调用 `sudo`。

| 场景 | 在仓库根目录执行 |
| --- | --- |
| 新机恢复软件包及配置 | `./scripts/install-packages.sh && ./install.sh` |
| 只安装清单中的软件包 | `./scripts/install-packages.sh` |
| 已有依赖，只部署配置 | `./install.sh` |

**软件包安装**由 [install-packages.sh](scripts/install-packages.sh) 负责。脚本锁定清单目录并复制两份清单，先用 pacman 安装官方包，再用 yay 处理外国包。外国包清单非空且缺少 yay 时会先构建 yay。清单也可能包含本地构建的软件，遇到找不到的包时需核对来源。失败后保留清单和已完成的软件包事务。

- **CPU 微码**随目标机选择。自动识别到 Intel 或 AMD 时分别使用 `intel-ucode` 或 `amd-ucode`，已识别的非 x86 架构跳过。检测失败会在安装前退出。核对硬件后可指定 `./scripts/install-packages.sh --microcode=intel`、`--microcode=amd` 或 `--microcode=skip`。
- **multilib** 在 x86_64 上始终检查。已启用时直接继续。未启用时，输入 `y` 或 `yes` 会备份 `/etc/pacman.conf`、启用仓库并执行 **`sudo pacman -Syu` 全系统升级**。回车、拒绝或无输入都会在修改前退出。
- [启用脚本](lib/enable-multilib.sh)会取消标准配置段的注释，缺少配置段时追加默认设置。遇到自定义注释块或符号链接时会停止。备份保存在 `/etc/pacman.conf.bak.<唯一后缀>`。如果升级中断，仓库设置和备份都会保留，请先完成 `sudo pacman -Syu` 再重试。

**配置部署**由 [install.sh](install.sh) 负责。它先[校验 Hyprland Lua 配置](scripts/verify-hyprland.sh)，再按以下顺序处理本机文件。

1. 链接 Bash、Zsh、Git 和 tmux 配置，在临时 tmux 服务中安装 TPM 和缺少的插件。
2. 链接 Codex 工作约定和专题说明、`~/.agents`、桌面与应用配置。仅在缺失时复制 [XDG 用户目录模板](.config/user-dirs.dirs)并创建空的 `~/.config/aria2-session` 队列。
3. 安装用户服务和 tmux 恢复配置，重新加载用户级 systemd，启用 `ssh-agent.service`。链接运行时脚本和 SSH 配置，将 `~/.ssh` 和 `~/.ssh/config` 的权限分别设为 `700` 和 `600`。
4. 检测到 v2rayN 且 `/usr/bin/v2rayn` 空缺时创建链接，最后安装 [pacman hook](lib/install-pacman-hooks.py)。

PAM 认证配置独立维护。`./install.sh` 不改动 `/etc/pam.d/system-auth`，也不初始化 Neovim 语言工具。参见 [PAM 检查与恢复](docs/pam-deployment.md)和 [Neovim 首次初始化](#neovim-首次初始化)。

### 系统服务验收

看到 `Configuration deployment completed.` 后，检查链接和服务。

```sh
readlink ~/.config/hypr
readlink ~/.zshrc
systemctl --user is-enabled ssh-agent.service

for unit in NetworkManager bluetooth sddm power-profiles-daemon; do
    printf '%s\n' "$unit.service"
    systemctl is-enabled "$unit.service"
    systemctl is-active "$unit.service"
done
```

前两项应指向 `~/.dotfiles` 内的对应路径，SSH agent 应为 `enabled`。如需立即使用，运行 `systemctl --user start ssh-agent.service`。Shell 仅在未设置 `SSH_AUTH_SOCK` 时采用 `$XDG_RUNTIME_DIR/ssh-agent.socket`。

系统服务按目标机需要启用。`enabled` 表示开机启动，`active` 表示当前正在运行。上面的四个服务分别用于网络、蓝牙、图形登录和电源模式切换。

## 首次启动

| 环节 | 预期行为和检查方法 |
| --- | --- |
| Hyprland | [登录脚本](.config/hypr/modules/autostart.lua)启动 Waybar、剪贴板历史、Fcitx5、v2rayN、aria2 和 hypr-persist。用 `hyprctl monitors` 检查屏幕，按 `Alt+Space` 试开 Rofi。 |
| Kitty 与 tmux | [同步桌面环境](.local/bin/scripts/sync-desktop-environment.sh)后启动 Polkit 代理和 Kitty。登录时自动打开的 Kitty 会创建或连接 `main`，在里面运行 `tmux display-message -p '#S'` 验证。`Alt+Enter` 另开普通 Kitty，需要时在 tmux 外执行 `tmux new-session -A -s main`。 |
| Zsh | 在终端执行 `zsh` 即可进入。首次交互启动若缺少 Oh My Zsh，[启动配置](.zshrc)会通过 Git 和 curl 安装，保留已有 `.zshrc` 与默认登录 Shell。下载失败时修复网络后重新启动 Zsh。 |
| Neovim | 首次执行 `nvim` 会联网安装插件。等待安装完成后，按下文检查语言服务、格式化器和语法解析器。 |

## 终端工具

[Kitty](.config/kitty/kitty.conf) 使用 JetBrains Mono Nerd Font，字号 11，关闭连字。Zsh 使用 Oh My Zsh 的 `agnoster` 主题、Vim 键位、命令语法高亮和耗时显示。下列命令适用于交互式 Zsh。已经打开的窗格可执行 `source ~/.zshrc`，也可以新开 Zsh。

灰色自动建议优先匹配命令历史，找不到时再用 Zsh 补全引擎。例如，安装 FreeRDP 后，即使从未运行过，输入 `sdl-f` 也可以提示 `sdl-freerdp3`。在行尾按 `→` 接受建议。

### Zsh 搜索与预览

在仓库根目录可以直接试用 `ff`、`ft` 和 `fcd`。在 FZF 中按回车确认，按 Esc 取消。

| 任务 | 命令示例 | 确认后 |
| --- | --- | --- |
| 按路径找文件 | `ff` 或 `ff init.lua` | 用 Neovim 打开选中的文件 |
| 按内容找代码 | `ft` 或 `ft 'require('` | 用 Neovim 打开文件并定位到匹配行 |
| 搜当前目录下的子目录 | `fcd` 或 `fcd nvim` | 切换当前 Shell 的工作目录 |
| 跳到常用目录 | `z nvim` | 按已有访问记录跳转 |

`ff` 和 `fcd` 用 fd 列出候选，再由 FZF 模糊筛选。`ft` 通过 ripgrep 实时搜索普通文本，小写查询忽略大小写，含大写时区分大小写，空查询不扫描内容。`require(` 中的括号无需按正则表达式转义。

**搜索范围包含隐藏文件、`.git`、`.env` 和忽略规则排除的路径。** 默认从当前目录开始，路径补全可指定起点。不递归跟随目录符号链接，内容搜索默认跳过二进制内容。大型目录搜索耗时可能较长，分享屏幕时留意预览中的敏感信息。Neovim 内的 [Telescope](.config/nvim/lua/plugins/telescope.lua) 使用自己的默认筛选规则。

#### 命令行快捷键

| 按键 | 使用方法 |
| --- | --- |
| `Ctrl+R` | 插入模式搜索历史，回车将选中命令放回命令行供编辑。在命令模式下保留重做。 |
| `Ctrl+T` | 在光标处插入文件或目录路径。可用 Tab 多选，再按回车插入。 |
| `Alt+C` | 搜索并切换目录，保留正在编辑的命令行。 |
| `**` 后按 Tab | 输入 `cat **` 搜索路径，或输入 `cd .config/**` 只在该目录下找子目录。普通 Tab 继续使用原有补全。 |
| `Esc`、`i` | 从插入模式进入命令模式、返回插入模式。命令模式下 `u` 撤销，`Ctrl+R` 重做。 |

#### FZF 预览操作

运行 `ff` 后，选中文件的内容默认显示在列表右侧。窗格不足 100 列时，预览移到列表下方。**按一次 `Ctrl+/` 隐藏预览，让列表占满搜索区域，再按一次恢复预览。** 在 tmux 分屏里查看长路径时尤其方便。

| FZF 内按键 | 作用 |
| --- | --- |
| `↑` / `↓` 或 `Ctrl+P` / `Ctrl+N` | 移到上一项或下一项 |
| `Shift+↑` / `Shift+↓` | 上下滚动预览内容，保持当前选择 |
| `Enter` / `Esc` | 确认选择或取消搜索 |

[预览脚本](.oh-my-zsh/custom/fzf-helper)用 bat 显示文件前 300 行，内容搜索时显示匹配行附近的文本并高亮命中行。目录用 eza 展示两层目录树，二进制文件显示类型和大小。`Ctrl+R` 历史搜索没有预览区。

### Zsh 文件列表与查看

[文件列表别名](.oh-my-zsh/custom/aliases.zsh)使用 eza，目录优先排列，终端中自动显示图标。需要 GNU ls 参数时使用 `command ls`。

| 命令 | 用途 |
| --- | --- |
| `ls` | 简洁列表 |
| `l` | 详细列表，包含隐藏项 |
| `ll` | 带表头和 Git 状态的详细列表 |
| `la` | 在 `ll` 的基础上显示隐藏项 |
| `lmt` | 在 `la` 的基础上按修改时间从新到旧排列 |
| `lt` | 两层目录树，包含隐藏项 |
| `b 文件` | bat 简洁高亮，关闭分页、边框和行号 |
| `bat 文件` | 使用 bat 默认显示与分页 |
| `btop` | 查看 CPU、内存、磁盘、网络和进程 |
| `copypath` / `copyfile 文件` | 复制当前路径或文件内容到剪贴板 |
| `extract 压缩包` / `als 关键词` | 解压文件或查找已加载的别名 |

`cat`、`tree` 仍调用原生命令。按修改时间排序使用 `lmt`，避免占用已有的 `llm` 命令。FZF、bat、eza 和 btop 沿用各自的默认配色。

## 虚拟机与容器

[官方仓库包清单](packages/pacman.txt)包含 KVM 桌面工具和 Docker Engine，保留 VirtualBox。只需补装这两套工具时，可在 Arch Linux 上运行以下命令。

```sh
sudo pacman -S --needed qemu-desktop libvirt virt-manager virt-viewer edk2-ovmf swtpm dnsmasq
sudo pacman -S --needed docker docker-compose docker-buildx
```

| 用途 | 工具 |
| --- | --- |
| 图形化管理虚拟机 | `virt-manager` 创建和管理虚拟机，`virt-viewer` 单独打开虚拟机控制台 |
| 命令行管理虚拟机 | `virt-install` 创建虚拟机，`virsh` 管理 libvirt 资源，`qemu-img` 管理磁盘镜像 |
| 虚拟机运行环境 | QEMU 使用内核 KVM 加速，OVMF 提供 UEFI 固件，swtpm 提供虚拟 TPM。libvirt 可调用 dnsmasq 为虚拟网络提供 DHCP 和 DNS |
| 容器与镜像 | `docker` 管理容器，`docker compose` 管理多服务项目，`docker buildx` 构建镜像 |

换机后可用 `test -r /dev/kvm && test -w /dev/kvm && echo OK` 检查当前用户对 KVM 设备的读写权限。用 `virsh --version`、`virt-install --version`、`docker --version`、`docker compose version` 和 `docker buildx version` 检查命令是否可用。

以上命令只安装软件包。使用系统级 libvirt 连接或本机 Docker Engine 前，需在目标机单独配置服务、访问权限和网络。虚拟机磁盘、容器卷和镜像需另外迁移。

## Neovim 首次初始化

[Neovim 入口](.config/nvim/init.lua)通过 lazy.nvim 管理插件。保留 [lazy-lock.json](.config/nvim/lazy-lock.json) 以便换机恢复版本。

1. 打开 `nvim`，等待插件下载和构建。已装有其他版本时，可用 `:Lazy restore` 恢复锁定版本。Markdown 预览插件构建时会调用 npm。
2. 运行 `:Mason` 确认 [Mason 管理的语言服务](.config/nvim/lua/plugins/mason-lspconfig.lua)已安装。失败时查看 `:MasonLog`，用 `:LspInstall lua_ls jsonls cssls bashls` 重试。执行 `:MasonInstall stylua prettier` 安装格式化器。
3. [Treesitter](.config/nvim/lua/plugins/nvim-treesitter.lua) 首次构建安装 12 个解析器。当前锁定版本要求 Neovim ≥ 0.12.0、tree-sitter CLI ≥ 0.26.1、C 编译器、curl 和 tar。缺少语法高亮时查看 `:messages`，执行 `:Lazy build nvim-treesitter`，等待完成后重新打开文件。
4. 在项目中打开一个源文件，用 `:checkhealth vim.lsp` 检查语言服务，用 `:ConformInfo` 确认格式化器。先按空格再按大写 `F` 可手动格式化。

| 文件类型 | [语言服务](.config/nvim/lua/plugins/nvim-lspconfig.lua) | [格式化器](.config/nvim/lua/plugins/conform.lua) |
| --- | --- | --- |
| Lua | `lua_ls` | StyLua |
| C、C++ | `clangd` | clang-format，4 空格缩进 |
| JSON、CSS | `jsonls`、`cssls` | Prettier |
| JSONC、SCSS、HTML、JavaScript、Markdown、YAML | 未单独配置 | Prettier |
| Bash | `bashls` | 未单独配置 |

保存时 Conform 会尝试格式化，超时设置为 500 毫秒，无适用格式化器时回退到 LSP。C/C++ 使用系统 `clang` 包中的工具。调试前运行 `command -v gdb`，准备带调试信息的可执行文件，按 `F9` 设置断点、`F5` 选择可执行文件。调试界面随会话打开和关闭。[调试配置](.config/nvim/lua/plugins/nvim-dap.lua)

### 编辑与项目导航

- [编辑选项](.config/nvim/lua/options.lua)启用相对行号、当前行高亮、4 空格缩进、系统剪贴板和持久撤销。普通模式下 `u` 撤销，`Ctrl+R` 重做，`yy` 复制当前行。
- [jb.nvim](.config/nvim/lua/plugins/jb.lua) 提供深色主题，`:colorscheme` 应显示 `jb`。[缩进参考线](.config/nvim/lua/plugins/indent-blankline.lua)标出当前作用域。[Neo-tree](.config/nvim/lua/plugins/neo-tree.lua) 保留默认宽度，显示隐藏项、跟随当前文件并突出已打开的文件。
- [nvim-cmp](.config/nvim/lua/plugins/nvim-cmp.lua) 整合语言服务、代码片段、缓冲区和路径补全。nvim-autopairs 自动配对括号与引号。补全菜单打开时按回车确认，未选中候选时可直接确认首项。
- [Gitsigns](.config/nvim/lua/plugins/gitsigns.lua) 在行号旁标记 Git 增删改。用 `:Gitsigns preview_hunk` 预览当前改动块，`:Gitsigns blame_line` 查看行提交记录。按空格后稍停可查看 [which-key 提示](.config/nvim/lua/plugins/which-key.lua)。

## tmux 和 Neovim 状态栏

两条状态栏把模式放在最左侧。tmux 保留 Powerline 箭头和鼠标操作，Neovim 使用一条全局状态栏。

| 颜色 | tmux | Neovim |
| --- | --- | --- |
| 淡紫 | 当前窗口、活动窗格边框 | 当前文件、活动分隔线、作用域 |
| 蓝色 | `NORMAL` | `NORMAL` |
| 绿色 | — | `INSERT` |
| 橙色 | `PREFIX` | `COMMAND` |
| 深灰蓝底、浅灰白字 | `COPY`、复制选区 | `VISUAL` |
| 红色 | 响铃提示 | `REPLACE`、错误、断点 |

**tmux** 左侧显示模式、会话和 Git 分支，右侧显示当前路径。终端不足 90 列时只显示末级目录，最长 14 个字符。[路径显示逻辑](.config/tmux-powerline/segments/status_path.sh)

**Neovim** 显示文件名、诊断、当前缓冲区的 `fileencoding` 和行列号。状态栏只读取编码信息。未指定编码时显示 `—`，有字节顺序标记时附加 `BOM`。Neovim 会规范化编码名称，例如 GBK 可能显示为 `CP936`。用 `:setlocal fileencoding? bomb?` 核对。Neovim 总宽不足 80 列时隐藏分支、改动数量、文件类型和百分比进度。[lualine 配置](.config/nvim/lua/plugins/lualine.lua)

调整 [Neovim 颜色](.config/nvim/lua/colors.lua)、[Powerline 主题](.config/tmux-powerline/themes/my-themes.sh)或 [tmux 样式](.tmux.conf)后，可运行 `python3 -B -m unittest discover -s tests -p test_status_colors.py` 检查共用色值。

## 快捷键清单

`Super` 表示 Windows/Meta 键。Hyprland 用 `Alt` 管理桌面窗口，tmux 用 `Ctrl+A` 作为前缀，Neovim 用空格作为 `<leader>`。在 Zsh 中参见[命令行快捷键](#命令行快捷键)和 [FZF 预览操作](#fzf-预览操作)。

### Hyprland

使用 dwindle 平铺布局，触控板三指横滑切换工作区。[Hyprland 快捷键配置](.config/hypr/modules/keybindings.lua)

| 快捷键 | 作用 |
| --- | --- |
| `Alt+Enter` | 打开普通 Kitty 终端 |
| `Alt+Q` | 关闭当前窗口 |
| `Alt+Backspace` | 退出 Hyprland 会话 |
| `Alt+E` | 打开 Dolphin 文件管理器 |
| `Alt+V` | 切换当前窗口的浮动状态 |
| `Alt+Space` | 打开 Rofi 应用启动器 |
| `Alt+W` | 打开窗口选择器 |
| `Alt+P` | 切换伪平铺状态 |
| `Alt+R` | 切换 dwindle 布局分割方式 |
| `Super+L` | 锁定屏幕 |
| `Alt+H/J/K/L` | 将焦点移向左/下/上/右窗口 |
| `Alt+Shift+H/J/K/L` | 与左/下/上/右方向的窗口交换位置 |
| `Alt+1`…`Alt+9`、`Alt+0` | 切换到工作区 1…9、10，同时将光标移到配置指定的位置（`corner=2`） |
| `Alt+Shift+1`…`Alt+Shift+9`、`Alt+Shift+0` | 将当前窗口移到工作区 1…9、10 |
| `Alt+Tab` | 切换名为 `magic` 的特殊工作区 |
| `Alt+Shift+Tab` | 将当前窗口移到 `magic` 特殊工作区 |
| `Alt+Up` / `Alt+Down` | 提高/降低音量 |
| `XF86AudioMute` | 切换输出静音 |
| `XF86AudioMicMute` | 切换麦克风静音 |
| `XF86AudioRaiseVolume` / `XF86AudioLowerVolume` | 调用亮度调整命令，分别增加/降低 5% |
| `XF86AudioPlay` / `XF86AudioPause` | 切换媒体播放/暂停 |
| `Alt+Left` / `Alt+Right` | 播放上一首/下一首 |
| `Print` | 截取当前屏幕并打开 Flameshot 编辑器 |
| `Alt+Print` | 截取光标所在屏幕并复制到剪贴板 |
| `Super+R` | 重新加载 Hyprland |
| `Alt+T` / `Alt+Shift+T` | 翻译剪贴板文本 / 在终端查看详细译文 |
| `Alt+N` / `Alt+Shift+N` | 清除通知 / 切换通知中心 |
| `Alt+B` | 在终端打开 `bluetoothctl` |
| `Alt+Shift+B` | 切换蓝牙开关 |
| `Alt+Shift+W` | 在终端打开 `nmtui` |
| `Super+P` | 依次切换平衡、性能、节能模式 |
| `Super+V` | 打开剪贴板历史选择器，并将选中内容复制到剪贴板 |

翻译快捷键把剪贴板文本交给 `trans` 处理，使用前请确认内容适合发送给翻译服务。媒体快捷键依赖 `playerctl`。

### tmux

前缀键是 `Ctrl+A`。连续按两次会向当前程序发送 `Ctrl+A`。窗口和窗格从 1 开始编号，关闭窗口后自动重新编号。每个窗格保留最多 100000 行回滚历史。[tmux 配置](.tmux.conf) · [跨窗格导航](.config/nvim/lua/plugins/vim-tmux-navigator.lua)

| 快捷键 | 作用 |
| --- | --- |
| `Ctrl+h/j/k/l`（不按前缀） | 通过 `vim-tmux-navigator` 在 tmux 窗格与 Neovim 窗口间切换焦点 |
| `Ctrl+A`，然后 `h/j/k/l` | 将当前窗格向左/下/上/右调整 5 格 |
| `Ctrl+A`，然后 `H/J/K/L` | 交换窗格，`H`、`K` 向上，`J`、`L` 向下 |
| `Ctrl+A`，然后 `c` | 在当前窗格的目录里快速新建窗口 |
| `Ctrl+A`，然后 `Shift+C` | 输入名称并按 `Enter`，在当前窗格的目录里新建命名窗口。按 `Esc` 或留空回车即可取消 |
| `Ctrl+A`，然后 `Shift+S` | 打开 tmux 自定义菜单，查看或调整选项和快捷键。按 `q` 退出 |
| `Ctrl+A`，然后 `\|` | 将窗格左右排列，中间为竖直分隔线（`split-window -h`） |
| `Ctrl+A`，然后 `-` | 将窗格上下排列，中间为水平分隔线（`split-window -v`） |
| 复制模式中的 `Ctrl+h/j/k/l` | 选择左/下/上/右窗格，这是复制模式中的单独绑定 |
| `Ctrl+A`，然后 `[` | 进入复制模式，用 vi 键位移动，按 `q` 退出 |
| `Ctrl+A`，然后 `Ctrl+S` / `Ctrl+R` | 通过 tmux-resurrect 手动保存 / 恢复会话 |
| `Ctrl+A`，然后 `d` | 分离当前客户端，保留会话 |

### Neovim

表中以 `Space` 开头的组合按顺序输入，例如先按空格再按 `w` 保存。[基础快捷键](.config/nvim/lua/keymaps.lua) · [插件快捷键](.config/nvim/lua/plugins/)

| 模式或场景 | 快捷键 | 作用 |
| --- | --- | --- |
| 普通模式 | `Space+w` / `Space+q` | 保存文件 / 退出 |
| 普通模式 | `Esc` | 清除搜索高亮 |
| 普通模式 | `Ctrl+h/j/k/l` | 向左/下/上/右切换窗口，vim-tmux-navigator 插件用于跨 Neovim 窗口和 tmux 窗格导航 |
| 普通模式 | `Space+e` | 切换文件树 |
| 普通模式 | `Space+f`，再按 `f` / `g` / `r` | 查找文件 / 搜索文本 / 查看最近文件 |
| 普通模式 | `Space+Shift+F` | 格式化当前文件 |
| LSP 附加后 | `gd` / `gD` / `gr` / `K` | 跳转到定义 / 声明 / 引用 / 查看悬浮文档 |
| LSP 附加后 | `Space+l`，再按 `r` / `a` / `d` | 重命名 / 代码操作 / 显示诊断 |
| Markdown 文件 | `Space+p`，再按 `m` | 打开 Markdown 预览 |
| 普通模式 | `F5` / `Shift+F5` (`<F17>`) | 启动或继续调试 / 终止调试 |
| 普通模式 | `F9` / `F10` / `F11` / `Shift+F11` (`<F23>`) | 切换断点 / 单步越过 / 单步进入 / 单步跳出 |
| 普通模式 | `Space+b` / `Space+Shift+B` | 切换断点 / 设置条件断点 |
| 插入模式补全 | `Ctrl+Space` / `Enter` | 打开补全 / 确认补全项 |
| 插入模式补全 | `Tab` / `Shift+Tab` | 选择下一项 / 上一项 |

### Fcitx5

[默认输入法组](.config/fcitx5/profile)包含美式键盘和拼音。[Fcitx5 快捷键配置](.config/fcitx5/config)

| 快捷键 | 作用 |
| --- | --- |
| `Super+Space` | 输入法触发键，同时配置为输入法组向前枚举键 |
| `Shift+Super+Space` | 输入法组向后枚举 |
| `Zenkaku_Hankaku` / `Hangul` | 配置文件中列出的额外输入法触发键名（X11 KeySym） |
| `Hangul_Hanja` / `Hangul_Romaja` | 激活 / 停用输入法 |
| 左 `Shift` | 备用触发键 |
| `Up` / `Down` | 上一页 / 下一页候选项 |
| `Shift+Tab` / `Tab` | 上一个 / 下一个候选项 |
| `Ctrl+Alt+P` | 切换预编辑文本 |

## 配置在哪里

| 想修改的内容 | 入口 |
| --- | --- |
| 桌面布局与自启 | [Hyprland 入口](.config/hypr/hyprland.lua) · [外观](.config/hypr/modules/look_and_feel.lua) · [按键](.config/hypr/modules/keybindings.lua) · [输入设备](.config/hypr/modules/input.lua) · [自启](.config/hypr/modules/autostart.lua) · [锁屏](.config/hypr/hyprlock.conf) |
| 状态栏、通知、启动器、壁纸 | [Waybar 配置](.config/waybar/config.jsonc) · [模块](.config/waybar/modules/) · [样式](.config/waybar/style.css) · [SwayNC](.config/swaync/) · [Rofi](.config/rofi/) · [Waypaper](.config/waypaper/) |
| 终端与会话 | [Kitty](.config/kitty/kitty.conf) · [tmux](.tmux.conf) · [状态栏主题](.config/tmux-powerline/) · [会话恢复](.config/systemd/user/tmux.service.d/restore.conf) |
| Shell 环境与启动 | [Bash 登录](.bash_profile) · [Bash 交互](.bashrc) · [Zsh 环境](.zshenv) · [Zsh 交互](.zshrc) · [Oh My Zsh 自定义配置](.oh-my-zsh/custom/) |
| 终端搜索与列表 | [FZF 按键及搜索函数](.oh-my-zsh/custom/fzf.zsh) · [内容检索与预览](.oh-my-zsh/custom/fzf-helper) · [eza 和 bat 别名](.oh-my-zsh/custom/aliases.zsh) |
| 编辑器 | [初始化](.config/nvim/init.lua) · [编辑选项](.config/nvim/lua/options.lua) · [按键](.config/nvim/lua/keymaps.lua) · [插件](.config/nvim/lua/plugins/) · [锁定版本](.config/nvim/lazy-lock.json) |
| 输入、显示和应用 | [Fcitx5](.config/fcitx5/) · [字体](.config/fontconfig/) · [Flameshot](.config/flameshot/) · [Zathura](.config/zathura/) · [aria2](.config/aria2/) · [Electron](.config/electron-flags.conf) · [XDG 用户目录模板](.config/user-dirs.dirs) |
| 软件包与系统配置 | [官方包](packages/pacman.txt) · [外国包](packages/aur.txt) · [安装脚本](scripts/install-packages.sh) · [hook 模板](system/pacman.d/hooks/) · [PAM 操作说明](docs/pam-deployment.md) |
| 部署脚本和用户服务 | [主安装器](install.sh) · [仓库维护脚本](scripts/) · [安装辅助函数与 hook 安装器](lib/) · [系统配置模板](system/) · [systemd 用户服务](.config/systemd/user/) |
| 桌面或 hook 调用的命令 | [运行时脚本](.local/bin/scripts/) 包含翻译、电源切换、壁纸恢复、桌面环境同步和包清单更新 |
| Codex | [工作约定](.codex/AGENTS.md) · [专题说明](.codex/agents/) |

## 维护与恢复

### 部署中断或需要还原

重复运行 `./install.sh` 会跳过指向正确位置的链接。需要替换普通文件或目录时，安装器先将原件保存为同目录的 `.bak`。如果普通文件或目录已有同名备份，安装会停止。先比较两者并保留需要的修改，解决冲突后重跑。原来指向其他位置的符号链接不会生成 `.bak`，需要还原时按原链接目标重建。已完成的部署步骤会保留。[链接与备份逻辑](lib/install-links.sh)

例如要还原 Bash 配置，先用 `readlink ~/.bashrc` 查看链接，并用 `less ~/.bashrc.bak` 核对备份内容。确认要恢复后，下列命令仅在目标仍指向本仓库且备份为普通文件时生效。

```sh
if [ "$(readlink "$HOME/.bashrc")" = "$HOME/.dotfiles/.bashrc" ] &&
   [ -f "$HOME/.bashrc.bak" ] && [ ! -L "$HOME/.bashrc.bak" ]; then
    mv -Tf -- "$HOME/.bashrc.bak" "$HOME/.bashrc"
fi
```

系统配置有各自的恢复方式。pacman hook 内容变化时会生成带唯一后缀的备份，遇到已有符号链接会保留并报错。要比较 PAM 配置，运行只读命令 `python3 scripts/install-pam.py check`，应用与恢复涉及 `/etc/pam.d/system-auth`，按专用说明操作。[PAM 部署与恢复](docs/pam-deployment.md)

### 维护软件包清单

[pacman hook](system/pacman.d/hooks/update-dotfiles-packages-list.hook) 在安装、升级或移除软件包后更新两份清单。`pacman -Qqen` 对应官方仓库的显式安装包，`pacman -Qqem` 对应显式安装的外国包。安装脚本读取清单快照，并在安装期间持锁，让 hook 跳过中间状态。要把当前机器作为新的重装基准，可手动刷新并检查差异。

```sh
./.local/bin/scripts/update-packages.sh
git diff -- packages/
```

查询失败会保留原清单。两份文件逐个发布，若写入阶段报错，检查提示中已更新的文件，排除问题后再刷新。[更新脚本](.local/bin/scripts/update-packages.sh)

### 终端排障

| 现象 | 检查和恢复 |
| --- | --- |
| `ff`、`ft`、`fcd` 不可用 | 在交互式 Zsh 执行 `whence -v ff ft fcd`，检查 `~/.zshrc` 链接、Oh My Zsh 和 `$ZSH_CUSTOM`。运行 `pacman -Q zsh fzf fd ripgrep bat eza neovim` 检查依赖。 |
| 快捷键行为不对 | 在交互式 Zsh 执行 `bindkey -M viins '^R'` 和 `bindkey -M vicmd '^R'`，预期分别为 `fzf-history-widget` 和 `redo`。FZF 在 `bindkey -v` 之后初始化。检查是否有后续脚本重新绑定按键。 |
| 列表或预览变成纯文本 | 缺少 eza 时保留原有文件列表别名，目录预览调用 `ls -A`。缺少 bat 时用 sed 预览文本。缺少 fzf 时跳过搜索集成。补齐依赖后新开 Zsh。 |
| 图标缺失 | 检查 [Kitty 字体](.config/kitty/kitty.conf)和 `ttf-jetbrains-mono-nerd`。执行 `fc-match 'JetBrainsMono Nerd Font'` 查看实际匹配的字体。 |
| 语言服务、调试或媒体键不可用 | 用 `:MasonLog`、`:ConformInfo` 检查编辑器工具。用 `command -v gdb` 和 `command -v playerctl` 分别检查调试和媒体控制依赖。两者未单独列入显式包清单。 |
| tmux 插件缺失 | 确认 `~/.tmux.conf` 已部署，运行 [`./scripts/install-tmux-plugins.sh`](scripts/install-tmux-plugins.sh) 补装 TPM 和缺少的插件。脚本使用临时 tmux 服务，保留已有插件。 |

### 桌面会话与壁纸排障

**桌面与终端分别保存会话。** [hypr-persist](.config/hypr/hypr-persist.toml) 每 30 秒保存一次窗口记录，启动时按窗口恢复，排除 Kitty、翻译弹窗和 v2rayN 等窗口。当前关闭了窗口几何及布局恢复。tmux-continuum 的自动保存间隔为 15 分钟，tmux-resurrect 负责恢复窗口和窗格。

[用户服务配置](.config/systemd/user/tmux.service.d/restore.conf)等待桌面环境就绪后再启动 tmux 服务。由服务启动时，恢复工作交给 `ExecStartPost`，避免重复恢复。存在 `~/tmux_no_auto_restore` 时，该步骤跳过自动恢复。

- **改完 Hyprland 配置**，先运行 `./scripts/verify-hyprland.sh`。看到 `config ok` 后，在当前桌面按 `Super+R` 重载。[校验入口](scripts/verify-hyprland.sh)
- **窗口恢复不完整**时检查 `~/.local/share/hypr-persist/sessions/` 中的快照。如果 Chrome 在桌面会话结束前退出，最后一次保存可能覆盖原快照。
- **重新登录后新窗格连接到旧桌面**时，在当前 Hyprland 会话内新开的普通 Kitty 中运行 `~/.local/bin/scripts/sync-desktop-environment.sh`，再在 tmux 中新开窗格检查。同步会更新用户服务、tmux 服务端和现存会话的环境，已运行的进程保留启动时的环境。
- **外屏壁纸不对**，用 `hyprctl monitors -j` 查看实际输出名，在 Waypaper 里分别为两块屏幕选图，选 `All` 会保存共用壁纸。设置会写回仓库。补齐缺失的素材后执行 `python3 ~/.local/bin/scripts/restore-wallpaper.py`，用 `hyprctl layers -j` 检查各屏壁纸图层。显示器变化后会等待 1 秒再恢复。[壁纸触发逻辑](.config/hypr/modules/wallpaper.lua) · [恢复脚本](.local/bin/scripts/restore-wallpaper.py)

## 测试

从仓库根目录运行。完整测试需要 Python 3、Bash、Git、tmux、Zsh 和上面的终端工具，当前用户需能在临时目录创建 tmux 套接字。若出现 `skipped`，请查看缺少的依赖。

```sh
python3 -B -m unittest discover -s tests -v
```

只验证部分功能时，可追加 `-p test_zsh_productivity.py` 等文件名过滤条件。测试使用临时目录、独立会话或模拟命令，实际桌面登录和新机安装仍需按[首次启动](#首次启动)逐项核对。

| 测试文件 | 验证行为 |
| --- | --- |
| [Zsh 搜索与预览](tests/test_zsh_productivity.py) | 使用 Zsh、fzf、fd、rg、bat 和 eza 检查忽略路径、预览、别名及缺少工具时的回退。在独立 tmux 中检查快捷键、补全、取消、目录切换和传给编辑器的路径及行号。 |
| [状态栏配色和路径](tests/test_status_colors.py) | 核对 Neovim、Powerline 与 tmux 的共用色值，检查不同宽度下的路径缩写和特殊字符。 |
| [剪贴板历史](tests/test_clipboard_history.py) | 验证取消、空选择或解码失败时保留原剪贴板，成功时复制完整内容。 |
| [桌面环境同步](tests/test_desktop_environment.py) | 启动独立 tmux 服务，模拟重新登录，检查留存会话和重新创建的 `main` 中的新窗口取得当前显示环境并清除旧音频地址。 |
| [软件包安装](tests/test_install_packages.py) | 在临时目录模拟仓库查询、授权与升级，检查 multilib 已启用、拒绝、确认、备份及失败退出路径。 |
| [pacman hook 安装](tests/test_pacman_hooks.py) | 在临时目录验证模板展开、首次与重复安装、升级备份、失败保全及符号链接覆盖设置。 |
| [壁纸恢复](tests/test_wallpaper_restore.py) | 模拟双屏素材缺失、共享渲染进程和素材补齐后的分屏恢复。 |
