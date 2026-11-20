# Dotfiles

此仓库集中管理个人 shell、终端、桌面环境、应用程序和系统集成配置。当前配置以 **Arch Linux、Hyprland 和 Wayland** 为中心；其他系统或桌面环境使用前，应先检查相关配置和安装脚本。

## 内容导航

| 路径 | 用途 |
| --- | --- |
| [`.bash_profile`](.bash_profile)、[`.bashrc`](.bashrc)、[`.zshenv`](.zshenv)、[`.zshrc`](.zshrc) | Bash 与 Zsh 启动配置 |
| [`.tmux.conf`](.tmux.conf)、[`.config/tmux-powerline/`](.config/tmux-powerline/) | tmux、状态栏及主题配置 |
| [`.gitconfig`](.gitconfig)、[`.ssh/config`](.ssh/config) | Git 与 SSH 客户端配置；部署前请检查其中的个人和主机相关设置 |
| [`.config/hypr/`](.config/hypr/) | Hyprland 配置，按 Lua 文件拆分为输入、快捷键、窗口规则、外观、程序和启动项等部分 |
| [`.config/waybar/`](.config/waybar/)、[`.config/swaync/`](.config/swaync/)、[`.config/rofi/`](.config/rofi/) | 状态栏、通知中心和应用启动器 |
| [`.config/waypaper/`](.config/waypaper/) | Waypaper 设置及各屏幕的壁纸分配 |
| [`.config/kitty/`](.config/kitty/)、[`.config/nvim/`](.config/nvim/)、[`.config/zathura/`](.config/zathura/) | 终端、Neovim 和文档阅读器配置 |
| [`.config/fcitx5/`](.config/fcitx5/)、[`.config/fontconfig/`](.config/fontconfig/)、[`.config/aria2/`](.config/aria2/) | 输入法、字体和下载器配置 |
| [`.config/systemd/user/`](.config/systemd/user/) | SSH agent 用户服务与 tmux 恢复配置 |
| [`.local/bin/scripts/`](.local/bin/scripts/) | 包清单更新、翻译、壁纸恢复和电源模式脚本 |
| [`packages/`](packages/) | pacman 与 AUR 软件包清单 |
| [`system/`](system/) | pacman hook 和 PAM 等系统级配置文件 |
| [`.oh-my-zsh/custom/`](.oh-my-zsh/custom/) | Oh My Zsh 自定义目录中的示例扩展 |
| [`.codex/agents/`](.codex/agents/) 与 [`.codex/AGENTS.md`](.codex/AGENTS.md) | Codex 个人规范模块及查阅入口 |
| [`install.sh`](install.sh) | 将仓库中的配置链接或复制到用户目录及系统位置的部署脚本 |
| [`scripts/install-packages.sh`](scripts/install-packages.sh) | 按软件包清单安装依赖 |
| [`scripts/install-pam.py`](scripts/install-pam.py) | 独立检查、部署和恢复 PAM 配置 |
| [`lib/`](lib/) | 安装脚本使用的辅助函数 |
| [`docs/`](docs/) | 长期使用与恢复说明 |
| [`LICENSE`](LICENSE) | 仓库许可 |

[`electron-flags.conf`](.config/electron-flags.conf) 通过软链接部署。[`user-dirs.dirs`](.config/user-dirs.dirs) 是首次部署模板，只在目标缺失时复制。已有文件保留本机 XDG 用户目录选择。

## 快捷键清单

本节列出仓库中明确配置的按键，以及仓库加载的插件快捷键；不包含应用程序自带的默认键位。`Super` 表示 Windows/Meta 键，`Ctrl` 表示 Control，`Alt` 表示 Alt；Neovim 的 `<leader>` 键设为空格。Hyprland 的主修饰键是 `Alt`。

### Hyprland

来源：[快捷键配置](.config/hypr/modules/keybindings.lua)。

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
| `Alt+Print` | 截取选定区域并复制到剪贴板 |
| `Super+R` | 重新加载 Hyprland |
| `Alt+T` / `Alt+Shift+T` | 调用普通/详细翻译脚本 |
| `Alt+N` / `Alt+Shift+N` | 执行 `swaync-client -C` / `swaync-client -t -sw` |
| `Alt+B` | 在终端打开 `bluetoothctl` |
| `Alt+Shift+B` | 切换蓝牙开关 |
| `Alt+Shift+W` | 在终端打开 `nmtui` |
| `Super+P` | 切换电源模式 |
| `Super+V` | 打开剪贴板历史选择器，并将选中内容复制到剪贴板 |

### tmux

来源：[tmux 配置](.tmux.conf)和 [Neovim 中的 vim-tmux-navigator 配置](.config/nvim/lua/plugins/vim-tmux-navigator.lua)。以下带前缀的按键需先按 `Ctrl+A`；按两次 `Ctrl+A` 会向程序发送字面上的 `Ctrl+A`。

| 快捷键 | 作用 |
| --- | --- |
| `Ctrl+h/j/k/l`（不按前缀） | 通过 `vim-tmux-navigator` 在 tmux pane 与 Neovim 窗口间切换焦点 |
| `Ctrl+A`，然后 `h/j/k/l` | 将当前 pane 向左/下/上/右调整 5 格 |
| `Ctrl+A`，然后 `H/J/K/L` | 按配置命令交换 pane：`H`、`K` 向上；`J`、`L` 向下 |
| `Ctrl+A`，然后 `|` | 将 pane 左右排列，中间为竖直分隔线（`split-window -h`） |
| `Ctrl+A`，然后 `-` | 将 pane 上下排列，中间为水平分隔线（`split-window -v`） |
| 复制模式中的 `Ctrl+h/j/k/l` | 选择左/下/上/右 pane；这是复制模式中的单独绑定 |

### Neovim

来源：[基础快捷键](.config/nvim/lua/keymaps.lua)和[插件快捷键](.config/nvim/lua/plugins/)。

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

来源：[Fcitx5 快捷键配置](.config/fcitx5/config)。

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

配置文件当前将 `Zenkaku_Hankaku` 和 `Hangul` 列为触发键。它们是 X11 KeySym 名称：前者表示日文全角/半角切换键，后者表示 Hangul 启停/切换键。[X.Org 的 KeySym 定义](https://www.x.org/releases/X11R7.6-RC1/doc/xproto/x11protocol.pdf)只能说明名称含义；仓库文件本身无法说明这些条目何时或由谁加入，也不能证明当前键盘上有对应的实体按键。

[Bash](.bashrc) 和 [Zsh](.zshrc) 启用了 vi 命令行编辑模式，但仓库没有进一步定义这两种模式的按键表。[SwayNC](.config/swaync/config.json) 配置启用了键盘快捷操作开关，但未在仓库中指定具体按键；[Kitty](.config/kitty/kitty.conf) 和 [Zathura](.config/zathura/zathurarc) 配置也未找到显式自定义按键映射。这些应用的默认键位未列入本清单。

## 部署

部署前先阅读 [`install.sh`](install.sh)，并确认脚本中的目标路径和操作适用于当前机器。脚本会建立配置链接：已正确链接的目标直接跳过；普通文件或目录仅在同名 `.bak` 不存在时备份一次。如果 `.bak` 已存在（包括悬空链接），脚本报错停止，保留目标和备份，由你决定合并或清理后再运行。指向错误位置的符号链接会直接替换，避免重建失败时丢失原链接。脚本还会启用用户级 `ssh-agent` 服务，并可能通过 `sudo` 安装 pacman hook 或创建 v2rayN 系统链接。若 `/usr/bin/v2rayn` 已被占用，则保留该入口。

部署 pacman hook 时，安装器先展开模板。内容与已安装文件相同就跳过，有差异就先将原文件备份到同目录的 `<文件名>.bak.<唯一后缀>`，再原子替换。若同名目标是符号链接（例如指向 `/dev/null` 以禁用 hook），安装器会报错并保留链接。

安装入口统一放在仓库根目录。仓库应位于 `$HOME/.dotfiles`；配置和软件包安装脚本沿用这个位置。按需要分别执行：

| 命令 | 用途 |
| --- | --- |
| `./scripts/install-packages.sh` | 安装软件包清单中的依赖，可能请求 sudo 权限 |
| `./install.sh` | 部署配置链接、tmux 插件及系统集成 |
| `./scripts/install-tmux-plugins.sh` | 按已部署的 tmux 配置补装 TPM 和缺失插件，可单独重跑 |
| `./scripts/verify-hyprland.sh` | 独立校验 Hyprland 配置，列出加载失败的模块。配置部署会在建立链接前执行此检查 |
| `./scripts/install-pam.py check` | 只读检查 PAM 差异；应用与恢复见下方独立说明 |

仓库维护命令集中在 `scripts/`。桌面快捷键和 pacman hook 使用的命令位于 `.local/bin/scripts/`。

确认这些操作符合预期后，从仓库根目录运行配置部署：

```sh
./install.sh
```

脚本在开始写入前说明本次部署范围，结束时显示“Configuration deployment completed”。脚本会下载缺失的 TPM 和 tmux 插件。发行版/AUR 软件包由 `scripts/install-packages.sh` 安装；Neovim 工具及 PAM 另有入口。这个完成状态不代表整机环境全部安装完成。

新 Arch 机器快速重建配置与依赖：将仓库克隆到 `~/.dotfiles`，先审核 `packages/` 中 AMD/NVIDIA、内核等硬件相关条目，再依次运行 `./scripts/install-packages.sh` 和 `./install.sh`。桌面恢复工具 `hypr-persist` 由 AUR 包清单安装。机器自己的 tmux 用户服务由 continuum 管理；不复制旧机器的 `hyprland-session.target`。浏览器资料、私人桌面快照、tmux 会话记录和壁纸素材不属于配置部署。

SSH agent 服务只执行 `enable`，不保证当前会话已经启动；新登录会话由用户 systemd 启动它，需要立即使用时可执行 `systemctl --user start ssh-agent.service`。Bash/Zsh 保留继承的 `SSH_AUTH_SOCK`；缺省时才根据有效的 `$XDG_RUNTIME_DIR` 设置本机 socket。

不要在未检查目标系统和现有文件的情况下直接运行。安装前也应检查 `.ssh/config` 等可能包含个人环境设置的文件。

恢复某个用户配置时，先确认目标是本安装脚本建立的链接，并检查 `.bak` 中的内容。例如恢复 `.bashrc`：

```sh
readlink "$HOME/.bashrc"
# 确认链接和备份后执行；若当前是普通文件，先保留并合并其内容。
unlink "$HOME/.bashrc"
mv -T -n -- "$HOME/.bashrc.bak" "$HOME/.bashrc"
```

Git 管理仓库内已提交配置的历史；这份 `.bak` 用于保留安装前用户目录里可能尚未纳入 Git 的配置。安装中途失败不会自动撤销此前已完成的链接，修复冲突后可重新运行。

**普通安装不再写入 PAM。** 需要部署仓库的认证配置时，先运行只读检查：

```sh
python3 scripts/install-pam.py check
```

独立入口限定操作 `/etc/pam.d/system-auth`，显式应用需要传入检查结果中的两个指纹；备份、应用和恢复步骤见 [PAM 部署说明](docs/pam-deployment.md)。

## 软件包清单

- [`packages/pacman.txt`](packages/pacman.txt) 和 [`packages/aur.txt`](packages/aur.txt) 分别记录显式安装的同步仓库包和外国包；后者可能包含本地构建包，不能保证每一项都能从 AUR 获取。
- [`scripts/install-packages.sh`](scripts/install-packages.sh) 在安装前固定两份输入；安装期间 hook 明确跳过刷新，避免中间事务缩减 AUR 清单。脚本可能调用 `sudo`，在外国包清单非空且缺少 yay 时下载、构建它。缺失清单会在安装前报错，空清单跳过对应阶段。
- [`.local/bin/scripts/update-packages.sh`](.local/bin/scripts/update-packages.sh) 使用 pacman 查询两类包，全部查询和排序成功后才逐个原子替换文件。查询失败保留两份旧清单；两个文件并非跨文件掉电事务，发布阶段失败会报告已更新的文件。运行后应检查 Git 差异，再决定是否保留。

两脚本使用同一目录锁；安装期间或另一轮更新期间，hook 立即跳过，不等待锁。安装结束不会自动刷新清单；失败时保留源清单，已成功安装的软件不会自动卸载。需要重新记录当前机器状态时，单独执行 `bash "$HOME/.dotfiles/.local/bin/scripts/update-packages.sh"`。快照仅用于本次安装并在结束时清理，不增加长期备份。

包管理脚本与配置部署脚本彼此独立；只需要部署配置时，不必运行包安装脚本。

## Neovim 首次初始化

先安装包清单中的系统依赖，再部署配置并打开 Neovim，等待 lazy.nvim 完成插件安装。锁定版本的 Treesitter 需要 Neovim 0.12、tree-sitter CLI 0.26.1 及以上、C 编译器、curl 和 tar；现有清单通过 `neovim`、`tree-sitter-cli`、`base-devel` 等提供依赖。

1. 在交互式 Neovim 中等待 Mason 自动安装 `lua_ls`、`jsonls`、`cssls`、`bashls` 对应的语言服务。用 `:Mason` 查看状态，失败查看 `:MasonLog`；重试可运行 `:LspInstall lua_ls jsonls cssls bashls`。Mason-LSPConfig 在 headless 模式下不会自动执行这份安装列表。
2. 执行 `:MasonInstall stylua prettier`，等待两个格式化器安装成功。`clangd` 和 `clang-format` 使用系统 `clang` 包提供的程序。
3. Treesitter 首次插件构建会安装配置声明的 12 个解析器，再更新已有解析器。已有插件的用户执行 `:Lazy build nvim-treesitter` 补初始化；失败查看 `:messages`、网络和编译依赖，然后重试。完成后重新打开文件或重启 Neovim。
4. 打开对应语言项目，使用 `:checkhealth vim.lsp` 检查语言服务、`:ConformInfo` 检查格式化器；格式化 Lua/JSON/C++ 样例并检查高亮。解析器缺失会给出一次修复提示。

这些操作需要联网，工具和解析器写入 Neovim 的用户数据目录（通常是 `$XDG_DATA_HOME/nvim`，未设置时为 `$HOME/.local/share/nvim`）。配置建链和插件下载完成，都不代表上述工具已全部初始化。普通打开文件不会触发解析器下载。

## Hyprland 会话说明

Hyprland 登录时执行一次 `hypr-persist`。它从自己的快照恢复窗口，并按 30 秒间隔保存到 `~/.local/share/hypr-persist/sessions/`。首次登录从当时的桌面开始记录。配置文件控制排除的窗口和布局选项。[hypr-persist 配置](.config/hypr/hypr-persist.toml)

在嵌套 Hyprland 0.57.2 中试用 hypr-persist 0.1.2-1 时，Chrome 多窗口恢复出现过窗口缺失和工作区错位。关闭布局与尺寸恢复后仍观察到工作区错位。若 Chrome 先于保存进程退出，最后一次保存可能覆盖包含 Chrome 窗口的快照。试用模拟了退出顺序，未覆盖整机重启。

桌面环境同步脚本将本次登录的 Wayland 等变量传给用户服务和 tmux，然后启动 Polkit 代理，打开一个连接 `main` 的 Kitty。tmux 窗口和分屏继续由 resurrect 恢复。普通退出快捷键 `Alt+Backspace` 直接退出 Hyprland。[登录入口](.config/hypr/modules/autostart.lua)

## 双屏壁纸与热插拔

Waypaper 的 [config.ini](.config/waypaper/config.ini) 由仓库管理，`install.sh` 将 `~/.config/waypaper` 链接到仓库目录。当前 `use_xdg_state = False`，因此在界面中更换壁纸、音量等设置会直接修改仓库配置。壁纸文件仍由本机 Steam Workshop 提供，不随 dotfiles 复制；其他机器需先准备对应壁纸，并核对屏幕名称。缓存和迁移前的配置备份保留在仓库外。

Hyprland 已关闭自带壁纸和启动标语。[wallpaper 模块](.config/hypr/modules/wallpaper.lua) 在登录时立即调用[恢复脚本](.local/bin/scripts/restore-wallpaper.py)。登录后接入或拔出屏幕时，从最后一次变化起等待 1 秒再恢复。脚本读取 Waypaper 保存的设置；使用 `linux-wallpaperengine` 时，清理旧渲染实例，为当前连接的每块屏幕分别恢复壁纸，不改写拔出屏幕的保存记录。明确指定屏幕的壁纸优先于 `All`。

素材缺失时，恢复脚本会记录屏幕名和文件路径，继续恢复其他有素材的屏幕。如果已有渲染进程同时为缺素材的屏幕提供壁纸，会保留该共享实例；素材补齐后再次恢复即可。

当前实现复用 Waypaper 2.9 的 Python 配置与后端接口；升级 Waypaper 后若恢复报错，应检查这两个接口。手动恢复可在桌面终端执行 `python3 ~/.local/bin/scripts/restore-wallpaper.py`。诊断屏幕识别使用 `hyprctl monitors -j`，检查重复壁纸图层使用 `hyprctl layers -j`。

两屏使用不同壁纸时，在 Waypaper 中分别选择 `eDP-1`（内屏）和 `HDMI-A-1`（副屏）再选壁纸；选择 `All` 会重新保存共用壁纸。如果窗口保留了拔插前的屏幕列表，关闭后从当前桌面重新打开。验收时检查单屏、重接双屏及连续拔插后各屏只有一个壁纸图层，且副屏保留原分配。

当前双屏显示已验证，物理拔插仍待现场验收。原配置目录备份为 `~/.config/waypaper.bak`，其中 `config.ini.before-dual-monitor-fix` 是此前修复壁纸前的备份。

回退自动恢复时，移除 `hyprland.lua` 中的 `wallpaper` 模块项，并在 `autostart.lua` 的启动回调恢复 `hl.exec_cmd("waypaper --restore")`，然后重载 Hyprland 配置。

## 首次启动行为

部署配置后，首次启动交互式 Zsh 并加载 [`.zshrc`](.zshrc) 时，如果 `~/.oh-my-zsh/oh-my-zsh.sh` 不存在，会自动下载并运行 Oh My Zsh 安装器，无需提前手动安装 Oh My Zsh。已有安装会直接加载。自动安装需要系统已具备 `git`、`curl` 且网络可用；安装时保留现有 `.zshrc`，不更改默认 Shell。失败会显示错误，排除原因后再次启动 Zsh 即会重试。

[`.zshenv`](.zshenv) 默认设置了本地 `127.0.0.1:10808` 代理。新机器应先启动对应代理，或按实际网络修改代理配置，否则自动下载可能失败。

Neovim 配置会获取 lazy.nvim 及其插件。tmux 的 Git 插件由部署脚本补齐，登录时加载已安装的插件。这些操作需要网络，并会写入用户目录；Neovim 的其余初始化步骤见上文“Neovim 首次初始化”。

## 修改规范

修改本仓库时遵循 [Codex 个人工作约定](.codex/AGENTS.md)。改配置时核对仓库源文件、安装位置和实际生效状态。遇到需求取舍、工程或部署问题时，从约定末尾的索引查阅相应小节。

仓库保留实际配置、安装入口和长期使用说明。按 2026-10-29 的整理决定，历史审查报告、实施计划及过程验证代码从当前目录移除，历史版本可通过 Git 查阅；后续一次性验证使用任务临时目录，完成后清理。
