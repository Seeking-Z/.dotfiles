# Arch Linux 个人 dotfiles

这套配置用于 Arch Linux 上的 Hyprland / Wayland 桌面。登录后，Kitty 连接到名为 `main` 的 tmux 会话；Neovim、Fcitx5、Waybar 和双屏壁纸使用仓库中的个人设置。安装器从 `~/.dotfiles` 读取配置，多数文件通过软链接生效，修改仓库文件也会影响本机。

[新机部署](#新机部署) · [首次启动](#首次启动) · [快捷键](#快捷键清单) · [配置在哪里](#配置在哪里) · [维护与恢复](#维护与恢复) · [测试](#测试)

## 新机部署

在新机器上以日常登录用户克隆仓库。已有检出时直接进入 `~/.dotfiles`。下文的仓库命令均从该目录执行。

```sh
git clone https://github.com/Seeking-Z/.dotfiles.git "$HOME/.dotfiles"
cd "$HOME/.dotfiles"
```

### 先核对这台机器的设置

| 项目 | 需要核对的内容 |
| --- | --- |
| 软件包与显卡 | 两份清单记录了原机显式安装的软件，含内核、AMD/NVIDIA 等硬件相关包。按目标机器调整清单，并检查 Hyprland 中的 NVIDIA 环境变量。[官方仓库包](packages/pacman.txt) · [外国包](packages/aur.txt) · [显卡环境](.config/hypr/modules/environment_variables.lua) |
| 显示器与壁纸 | 当前布局为 `eDP-1` 内屏和旋转的 `HDMI-A-1` 外屏。根据实际输出名、刷新率和位置调整；壁纸素材需要另行准备，Waypaper 保存的是本机 Steam Workshop 路径。[显示器](.config/hypr/modules/monitors.lua) · [壁纸](.config/waypaper/config.ini) |
| 网络代理 | 交互式 Bash 和 Zsh 配置使用 `127.0.0.1:10808`。首次下载插件前，先启动对应代理或按本机网络修改设置。[Bash](.bashrc) · [Zsh](.zshenv) |
| 个人身份 | 确认提交者姓名、邮箱、SSH 主机别名和身份文件路径适用于新机器。[Git](.gitconfig) · [SSH](.ssh/config) |

### 选择安装方式

**依赖已装好，只部署配置。** 安装器会先用 Hyprland 校验 Lua 配置，再建立链接、补装 tmux 插件并启用用户级 SSH agent。请在可访问用户 systemd 的普通用户会话中执行。安装 pacman hook 或创建可选的 v2rayN 系统链接时，脚本可能调用 `sudo`。

```sh
./install.sh
```

**新机同时恢复软件包和配置。** 软件包脚本先用 pacman 安装官方仓库包，再用 yay 处理外国包；缺少 yay 时会尝试构建。外国包清单可能包含本地构建的软件，遇到找不到的包时检查其来源。两步依次成功才算完成部署。

在 x86_64 上，安装脚本会先用 `pacman-conf --repo-list` 检查 `multilib`，与清单里有哪些包无关。已启用时直接继续。未启用时，输入 `y` 或 `yes` 才会备份 `/etc/pacman.conf`、启用仓库并执行 `sudo pacman -Syu` 同步和升级系统。直接回车、拒绝或没有输入都会在修改前退出。

[启用脚本](lib/enable-multilib.sh)会取消标准配置段的注释，缺少配置段时追加默认设置。遇到自定义注释块或符号链接时会停止，请手动核对。备份路径为 `/etc/pacman.conf.bak.<唯一后缀>`。如果升级中断，已启用的仓库和备份会保留，请先完成 `sudo pacman -Syu` 再重试安装。

```sh
./scripts/install-packages.sh && ./install.sh
```

软件包脚本按目标机 CPU 选择微码，Intel 使用 `intel-ucode`，AMD 使用 `amd-ucode`。自动检测失败时会在安装前退出。核对 CPU 后可运行 `./scripts/install-packages.sh --microcode=intel` 或使用 `--microcode=amd`，也可用 `--microcode=skip` 跳过此次微码安装。已识别的非 x86 架构自动跳过微码，其他包仍需按目标架构核对。

看到 `Configuration deployment completed.` 后，用 `readlink ~/.config/hypr` 核对链接应指向 `~/.dotfiles/.config/hypr`，用 `systemctl --user is-enabled ssh-agent.service` 确认输出 `enabled`。当前会话若需要立即使用 agent，执行 `systemctl --user start ssh-agent.service`。已有 XDG 用户目录设置会保留，只有缺失时才复制模板。PAM 认证配置有独立的[检查与恢复入口](docs/pam-deployment.md)。

### 系统服务验收

在目标机上检查需要的服务。NetworkManager 管理网络，bluetooth 提供蓝牙，sddm 提供图形登录，power-profiles-daemon 支持电源模式切换。

```sh
for unit in NetworkManager bluetooth sddm power-profiles-daemon; do
    printf '%s\n' "$unit.service"
    systemctl is-enabled "$unit.service"
    systemctl is-active "$unit.service"
done
```

`enabled` 表示已配置开机启动，`active` 表示当前正在运行。按目标机的网络管理器、显示管理器和硬件用途决定启用项。

## 首次启动

- **Zsh**：第一次打开交互式 Zsh 时，缺少 Oh My Zsh 会触发下载安装，需要 Git、curl 和可用网络。安装器保留现有 `.zshrc` 和默认 Shell；下载失败后，修复网络并重新打开 Zsh 即可重试。[启动配置](.zshrc)
- **tmux**：部署脚本会补装 TPM 及缺失插件。若下载中断，可单独运行 `./scripts/install-tmux-plugins.sh`。登录桌面后，在 Kitty 中执行 `tmux display-message -p '#S'`，预期输出 `main`。[tmux 配置](.tmux.conf)
- **Hyprland**：登录时启动 Waybar、Fcitx5 和 hypr-persist；桌面环境变量同步到用户服务和 tmux 后，再启动 Polkit 代理并打开 Kitty。用 `hyprctl monitors` 核对屏幕，用 `Alt+Space` 试开应用启动器。[登录入口](.config/hypr/modules/autostart.lua)

### Zsh 搜索与预览

安装清单包含 `fzf`、`fd`、`ripgrep`、`bat`、`eza`。新开 Zsh 窗格即可使用，也可在已有窗格执行 `source ~/.zshrc`。Oh My Zsh 加载[搜索函数](.oh-my-zsh/custom/fzf.zsh)和[别名](.oh-my-zsh/custom/aliases.zsh)后，`.zshrc` 先启用 Vim 模式，再初始化 FZF 按键。

| 命令或按键 | 用法 |
| --- | --- |
| `ff`、`ff init.lua` | 筛选文件路径，回车用 Neovim 打开。 |
| `ft`、`ft 'require('` | 实时搜索普通文本，回车跳到匹配行。小写查询忽略大小写，含大写时区分大小写。空查询不扫描内容。 |
| `fcd`、`fcd nvim`、`Alt+C` | 预览目录树并切换目录。原有 `z` 仍可按访问历史跳转。 |
| `Ctrl+R` | Zsh 插入模式搜索历史命令，命令模式保留重做。 |
| `Ctrl+T` | 在光标处插入路径，支持用 Tab 多选。 |
| `**` 后按 Tab | 例如输入 `cat **` 或 `cd .config/**` 后按 Tab 模糊补全。普通 Tab 沿用原有补全。 |

搜索从当前目录或补全指定的目录开始，包含隐藏文件、`.git`、`.env` 和忽略规则排除的路径，不递归跟随目录符号链接。大型目录搜索耗时可能较长。内容搜索默认跳过二进制内容。分享屏幕时留意预览中可能出现的敏感信息。

用方向键或 `Ctrl+P`、`Ctrl+N` 移动，回车确认，Esc 取消。`Ctrl+/` 切换预览，`Shift+↑`、`Shift+↓` 滚动预览。窗口不足 100 列时预览移到下方。[预览脚本](.oh-my-zsh/custom/fzf-helper)默认显示文本前 300 行，内容搜索显示匹配行附近的文本。二进制文件显示类型与大小，目录显示两层目录树。

### Zsh 文件列表与查看

| 命令 | 用法 |
| --- | --- |
| `ls`、`l` | eza 简洁列表、含隐藏项的详细列表。使用 `command ls` 调用原生 ls。 |
| `ll`、`la` | 带表头和 Git 状态的详细列表，`la` 同时显示隐藏项。 |
| `lmt`、`lt` | 分别按修改时间从新到旧排列、显示两层目录树，均包含隐藏项，目录优先。保留已有 `llm`。 |
| `b 文件`、`bat 文件` | 简洁高亮且不分页、使用 bat 默认显示。保留原生 `cat` 和 `tree`。 |

### Neovim 首次初始化

1. 打开 `nvim`，等待 lazy.nvim 下载插件。当前锁定的 Treesitter 插件要求 Neovim 0.12.0 及以上、tree-sitter CLI 0.26.1 及以上，并需要 C 编译器、curl 和 tar。[插件入口](.config/nvim/init.lua)
2. 在交互式 Neovim 中运行 `:Mason`，确认 `lua_ls`、`jsonls`、`cssls`、`bashls` 对应的语言服务已装好。失败时查看 `:MasonLog`，用 `:LspInstall lua_ls jsonls cssls bashls` 重试。[语言服务](.config/nvim/lua/plugins/mason-lspconfig.lua)
3. 执行 `:MasonInstall stylua prettier` 安装格式化器。C/C++ 使用系统 `clang` 包提供的 `clangd` 和 `clang-format`。[格式化配置](.config/nvim/lua/plugins/conform.lua)
4. 首次构建会安装 12 个 Treesitter 解析器。缺少高亮或构建中断时，查看 `:messages`，执行 `:Lazy build nvim-treesitter`，完成后重新打开文件。[解析器配置](.config/nvim/lua/plugins/nvim-treesitter.lua)

打开一个 Lua、JSON 或 C++ 项目，用 `:checkhealth vim.lsp` 检查语言服务，运行 `:ConformInfo` 查看当前文件的格式化器，再依次按空格和大写 `F` 试一次格式化。

换机时保留 [lazy-lock.json](.config/nvim/lazy-lock.json)，首次联网启动会按锁定版本安装缺少的插件。若目标机器已有其他版本，可运行 `:Lazy restore` 恢复到锁定版本。终端需支持真彩色，图标使用 Nerd Font。仓库的 Kitty 配置已选用 JetBrains Mono Nerd Font。

默认使用 [jb.nvim 深色主题](.config/nvim/lua/plugins/jb.lua)。运行 `:colorscheme` 应显示 `jb`。在 Git 项目中修改已跟踪的文件，行号旁会显示改动标记，底部全局状态栏显示当前文件的增删改数量。用 `:Gitsigns preview_hunk` 查看当前改动，`:Gitsigns blame_line` 按需查看行提交记录。输入 `{` 后按回车可展开成对的大括号，补全菜单出现时回车仍确认补全。

### tmux 和 Neovim 状态栏

两条状态栏最左侧各自显示当前模式。蓝色表示 `NORMAL`，绿色表示 Neovim 的 `INSERT`，橙色表示 tmux 的 `PREFIX` 或 Neovim 的 `COMMAND`，天青色表示 `COPY` 或 `VISUAL`。淡紫色标出活动窗口、窗格边框和当前文件。tmux 保留 Powerline 箭头，鼠标仍然可用。终端不足 90 列时，tmux 右侧只显示末级目录，给窗口名留出空间。

Neovim 显示当前缓冲区的 `fileencoding`，可用 `:setlocal fileencoding? bomb?` 核对。未指定编码时显示 `—`，有字节顺序标记时附加 `BOM`。Neovim 会规范化编码名称，例如 GBK 显示为 `CP936`。状态栏不改变读写编码。终端不足 80 列时，Neovim 隐藏分支、改动数量、文件类型和进度，优先显示文件名、诊断、编码与行列号。

调整 [Neovim 颜色](.config/nvim/lua/colors.lua)、[Powerline 主题](.config/tmux-powerline/themes/my-themes.sh) 或 [tmux 样式](.tmux.conf) 后，运行 `python3 -m unittest discover -s tests -p test_status_colors.py` 检查共用色值。

## 快捷键清单

以下按键来自本仓库的显式配置和导航插件。`Super` 表示 Windows/Meta 键，`Ctrl` 表示 Control，`Alt` 表示 Alt；Neovim 的 `<leader>` 键设为空格。Hyprland 的主修饰键是 `Alt`。

### Hyprland

方向键与媒体键也有个人绑定。[Hyprland 快捷键配置](.config/hypr/modules/keybindings.lua)

| 快捷键 | 作用 |
| --- | --- |
| `Alt+Enter` | 打开终端 |
| `Alt+Q` | 关闭当前窗口 |
| `Alt+Backspace` | 退出 Hyprland 会话 |
| `Alt+E` | 打开文件管理器 |
| `Alt+V` | 切换当前窗口的浮动状态 |
| `Alt+Space` | 打开应用启动器 |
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
| `Print` | 截取选定区域并打开截图编辑器 |
| `Alt+Print` | 截取光标所在屏幕并复制到剪贴板 |
| `Super+R` | 重新加载 Hyprland |
| `Alt+T` / `Alt+Shift+T` | 翻译剪贴板文本 / 在终端查看详细译文 |
| `Alt+N` / `Alt+Shift+N` | 清除通知 / 切换通知中心 |
| `Alt+B` | 在终端打开 `bluetoothctl` |
| `Alt+Shift+B` | 切换蓝牙开关 |
| `Alt+Shift+W` | 在终端打开 `nmtui` |
| `Super+P` | 切换电源模式 |
| `Super+V` | 打开剪贴板历史选择器，并将选中内容复制到剪贴板 |

### tmux

前缀键是 `Ctrl+A`。连续按两次会向当前程序发送 `Ctrl+A`。[tmux 配置](.tmux.conf) · [跨窗格导航](.config/nvim/lua/plugins/vim-tmux-navigator.lua)

| 快捷键 | 作用 |
| --- | --- |
| `Ctrl+h/j/k/l`（不按前缀） | 通过 `vim-tmux-navigator` 在 tmux pane 与 Neovim 窗口间切换焦点 |
| `Ctrl+A`，然后 `h/j/k/l` | 将当前 pane 向左/下/上/右调整 5 格 |
| `Ctrl+A`，然后 `H/J/K/L` | 按配置命令交换 pane：`H`、`K` 向上；`J`、`L` 向下 |
| `Ctrl+A`，然后 `c` | 在当前窗格的目录里快速新建窗口 |
| `Ctrl+A`，然后 `Shift+C` | 输入名称并按 `Enter`，在当前窗格的目录里新建命名窗口。按 `Esc` 或留空回车即可取消 |
| `Ctrl+A`，然后 `Shift+S` | 打开 tmux 自定义菜单，查看或调整选项和快捷键。按 `q` 退出 |
| `Ctrl+A`，然后 `\|` | 将 pane 左右排列，中间为竖直分隔线（`split-window -h`） |
| `Ctrl+A`，然后 `-` | 将 pane 上下排列，中间为水平分隔线（`split-window -v`） |
| 复制模式中的 `Ctrl+h/j/k/l` | 选择左/下/上/右 pane；这是复制模式中的单独绑定 |

### Neovim

表中以 `Space` 开头的组合按顺序输入，例如先按空格再按 `w` 保存。[基础快捷键](.config/nvim/lua/keymaps.lua) · [插件快捷键](.config/nvim/lua/plugins/)

| 模式或场景 | 快捷键 | 作用 |
| --- | --- | --- |
| 普通模式 | `Space+w` / `Space+q` | 保存文件 / 退出 |
| 普通模式 | `Esc` | 清除搜索高亮 |
| 普通模式 | `Ctrl+h/j/k/l` | 向左/下/上/右切换窗口；vim-tmux-navigator 插件用于跨 Neovim 窗口和 tmux pane 导航 |
| 普通模式 | `Space+e` | 切换文件树 |
| 普通模式 | `Space+f`，再按 `f` / `g` / `r` | 查找文件 / 搜索文本 / 查看最近文件 |
| 普通模式 | `Space+Shift+F` | 格式化当前文件 |
| LSP 附加后 | `gd` / `gD` / `gr` / `K` | 跳转到定义 / 声明 / 引用 / 查看悬浮文档 |
| LSP 附加后 | `Space+l`，再按 `r` / `a` / `d` | 重命名 / 代码操作 / 显示诊断 |
| 普通模式 | `Space+p`，再按 `m` | 打开 Markdown 预览 |
| 普通模式 | `F5` / `Shift+F5` (`<F17>`) | 继续调试 / 终止调试 |
| 普通模式 | `F9` / `F10` / `F11` / `Shift+F11` (`<F23>`) | 切换断点 / 单步越过 / 单步进入 / 单步跳出 |
| 普通模式 | `Space+b` / `Space+Shift+B` | 切换断点 / 设置条件断点 |
| 插入模式补全 | `Ctrl+Space` / `Enter` | 打开补全 / 确认补全项 |
| 插入模式补全 | `Tab` / `Shift+Tab` | 选择下一项 / 上一项 |

### Fcitx5

[Fcitx5 快捷键配置](.config/fcitx5/config)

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
| 桌面布局、按键、自启、锁屏 | [Hyprland](.config/hypr/) |
| 状态栏、通知、启动器、壁纸 | [Waybar](.config/waybar/) · [SwayNC](.config/swaync/) · [Rofi](.config/rofi/) · [Waypaper](.config/waypaper/) |
| 终端、tmux、编辑器 | [Kitty](.config/kitty/) · [tmux](.tmux.conf) · [状态栏主题](.config/tmux-powerline/) · [Neovim](.config/nvim/) |
| Shell 环境与启动 | [Bash 登录](.bash_profile) · [Bash 交互](.bashrc) · [Zsh 环境](.zshenv) · [Zsh 交互](.zshrc) · [Oh My Zsh 自定义配置](.oh-my-zsh/custom/) |
| 输入、显示和应用 | [Fcitx5](.config/fcitx5/) · [字体](.config/fontconfig/) · [Flameshot](.config/flameshot/) · [Zathura](.config/zathura/) · [aria2](.config/aria2/) · [Electron](.config/electron-flags.conf) · [XDG 用户目录模板](.config/user-dirs.dirs) |
| 安装和系统集成 | [主安装器](install.sh) · [仓库维护脚本](scripts/) · [安装辅助函数与 hook 安装器](lib/) · [系统配置模板](system/) · [systemd 用户服务](.config/systemd/user/) |
| 桌面或 hook 调用的命令 | [运行时脚本](.local/bin/scripts/) 包含翻译、电源切换、壁纸恢复、桌面环境同步和包清单更新 |
| Codex 个人设置 | [配置](.codex/config.toml) · [工作约定](.codex/AGENTS.md) · [专题说明](.codex/agents/) |

## 维护与恢复

### 部署中断或需要还原

重复运行 `./install.sh` 会跳过指向正确位置的链接。需要替换普通文件或目录时，安装器先将原件保存为同目录的 `.bak`。目标和备份同时存在时，先比较两者并保留需要的修改，解决冲突后重跑。已完成的部署步骤会保留。[链接与备份逻辑](lib/install-links.sh)

例如要还原 Bash 配置，先用 `readlink ~/.bashrc` 查看链接，并用 `less ~/.bashrc.bak` 核对备份内容。确认要恢复后，在目标仍指向本仓库、备份为普通文件时执行：

```sh
if [ "$(readlink "$HOME/.bashrc")" = "$HOME/.dotfiles/.bashrc" ] &&
   [ -f "$HOME/.bashrc.bak" ] && [ ! -L "$HOME/.bashrc.bak" ]; then
    mv -Tf -- "$HOME/.bashrc.bak" "$HOME/.bashrc"
fi
```

系统配置有各自的恢复方式。pacman hook 内容变化时会生成带唯一后缀的备份，遇到已有符号链接会保留并报错。要比较 PAM 配置，运行只读命令 `python3 scripts/install-pam.py check`；应用与恢复涉及 `/etc/pam.d/system-auth`，按专用说明操作。[PAM 部署与恢复](docs/pam-deployment.md)

### 维护软件包清单

pacman 事务完成后，hook 会更新两份显式安装包清单。安装脚本读取清单快照，并在安装期间持锁，让 hook 跳过中间状态。要把当前机器作为新的重装基准，可以手动刷新，再检查差异：

```sh
./.local/bin/scripts/update-packages.sh
git diff -- packages/
```

查询失败会保留原清单。两份文件逐个发布，若写入阶段报错，检查提示中已更新的文件，排除问题后再刷新。[更新脚本](.local/bin/scripts/update-packages.sh)

### 桌面会话与壁纸排障

- **改完 Hyprland 配置**，先运行 `./scripts/verify-hyprland.sh`。看到 `config ok` 后，在当前桌面按 `Super+R` 重载。[校验入口](scripts/verify-hyprland.sh)
- **窗口恢复不完整**，检查 `~/.local/share/hypr-persist/sessions/` 中的快照。hypr-persist 每 30 秒保存桌面窗口；tmux 分屏由 resurrect 恢复。如果 Chrome 在桌面会话结束前退出，最后一次保存可能覆盖原快照。[恢复配置](.config/hypr/hypr-persist.toml)
- **外屏壁纸不对**，用 `hyprctl monitors -j` 查看实际输出名，在 Waypaper 里分别为两块屏幕选图；选 `All` 会保存共用壁纸。设置会写回仓库。补齐缺失的素材后执行 `python3 ~/.local/bin/scripts/restore-wallpaper.py`，用 `hyprctl layers -j` 检查各屏壁纸图层。显示器变化后会等待 1 秒再恢复。[壁纸触发逻辑](.config/hypr/modules/wallpaper.lua) · [恢复脚本](.local/bin/scripts/restore-wallpaper.py)

## 测试

在装有 Python 3 和 tmux 的环境里，从仓库根目录运行 `python3 -B -m unittest discover -s tests`。

| 测试文件 | 验证行为 |
| --- | --- |
| [Zsh 搜索与预览](tests/test_zsh_productivity.py) | 使用 Zsh、fzf、fd、rg、bat 和 eza 检查忽略路径、预览、别名及缺少工具时的回退。在独立 tmux 中检查快捷键、补全、取消、目录切换和传给编辑器的路径及行号。 |
| [桌面环境同步](tests/test_desktop_environment.py) | 启动独立 tmux 服务，模拟重新登录，检查留存会话和重新创建的 `main` 中的新窗口取得当前显示环境并清除旧音频地址。 |
| [软件包安装](tests/test_install_packages.py) | 在临时目录模拟仓库查询、授权与升级，检查 multilib 已启用、拒绝、确认、备份及失败退出路径。 |
| [pacman hook 安装](tests/test_pacman_hooks.py) | 在临时目录验证模板展开、首次与重复安装、升级备份、失败保全及符号链接覆盖设置。 |
| [壁纸恢复](tests/test_wallpaper_restore.py) | 模拟双屏素材缺失、共享渲染进程和素材补齐后的分屏恢复。 |
