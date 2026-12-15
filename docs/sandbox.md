# Firejail 测试沙箱

在日常用户的终端运行 `sandbox`，默认进入临时的离线 Zsh。用 `exit` 或 Ctrl+D 结束。普通使用直接运行在宿主内核上，只有开发者的网络回归脚本会启动临时 QEMU。

## 常用命令

```bash
sandbox
sandbox -- python3
sandbox --share -- zsh
sandbox --gui
sandbox --gui --software
sandbox --gui --share -- zathura ~/Sandbox/input/example.pdf
sandbox --gui --online --share
sandbox --online --lan
sandbox --list
sandbox --groups
```

程序和参数放在 `--` 后，启动器原样传递，宿主 shell 仍会先展开 `~` 和变量。未指定程序时，图形实例打开 Kitty。初始程序退出或关闭外层窗口会结束实例。多开时可用 `--name` 指定当前用户唯一的名称。

沙箱内 Zsh 提示符显示实例名和启动时授予的权限。例如 `sandbox/api OFFLINE GROUP=frontend,backend SHARE` 表示 api 可和两个实验组通信并使用交换目录，没有公网和物理局域网出口。`ONLINE` 表示允许公网访问，不能据此判断此刻是否连通。图形桌面会额外显示 `GUI GPU`（硬件渲染）或 `GUI SW`（软件渲染）。

| 开关 | 本次新增权限 |
| --- | --- |
| 默认 | 自身回环、私有家目录、临时文件系统和筛选后的只读配置 |
| `--share` | 实时只读 `~/Sandbox/input`，持久读写 `~/Sandbox/output` |
| `--online` | 经物理默认出口访问公网 IPv4，使用 223.5.5.5 和 119.29.29.29 解析域名 |
| `--lan` | 当前物理出口的直连 IPv4 局域网，单独启用时按 IP 访问 |
| `--group 名称` | 一个独立的二层实验网络，可重复 |
| `--gui` | 嵌套 Hyprland、一个 GPU 渲染节点、独立的 Xwayland、会话 D-Bus、拼音与剪贴板 |
| `--gui --software` | 用 Weston 和 Sway 提供独立桌面，不开放 GPU |

多个 `--share` 实例可互相修改甚至删除历史输出。首次使用时会创建交换目录。只放准备交给测试程序的数据，避免硬链接、套接字或挂载点。不要在宿主直接执行输出或信任其中的链接。开放网络后，程序可以发送它能读取的任何数据，包括共享文件和配置快照。

### 三个实例协同

在三个终端分别运行以下命令。

```bash
sandbox --name web --group frontend --online
sandbox --name api --group frontend --group backend
sandbox --name database --group backend --share
```

用 `sandbox --groups` 查找各组中成员的实际 IPv4 地址。服务应监听该地址或实例内的 `0.0.0.0`。只有共同组内的成员能直连。中间的 api 可主动转发应用数据，内核转发关闭。没有组间 DNS。最后一个成员离开时网桥释放，地址可能重用。

名称支持 1 至 32 个小写字母、数字、下划线和连字符。重复组自动去重。总共四个接口，公网和局域网共用一个，因此有外部出口时最多三个组。列表的 OFFLINE 表示没有外部出口，仍可能有实验网络。

## 新机准备

使用 Arch Linux、cgroup v2、可用的 systemd 用户会话、支持网络命名空间的 Firejail、Bubblewrap 和 libseccomp。需要 Python 3、Git、Zsh、tmux、Neovim、FZF 等本仓库的常用工具。先按 [README](../README.md) 完成普通部署、Oh My Zsh、tmux 插件及 Neovim 首次初始化。普通 `install.sh` 链接沙箱用户配置和脚本，不安装网络服务。

```bash
cd ~/.dotfiles
sandbox --sync-deps
sandbox --check
```

`--sync-deps` 在没有活动实例时运行。从本地 Oh My Zsh、TPM、Powerline、导航插件及 lazy-lock 所列插件的 Git HEAD 导出代码，并复制已安装的 Tree-sitter 解析器和选定的 Mason 开发工具。仅从可信安装同步。更新插件后重新执行。缓存位于 `~/.cache/dotfiles-sandbox/plugins`。启动不会自动下载缺失插件。

每次启动都按 [允许清单](../.config/sandbox/dotfiles.allow) 从 Git 枚举当前工作区，包括未提交和未忽略的新文件。快照排除忽略项、外部链接、特殊文件、硬链接、二进制文件、超过 2 MiB 的文件及命中敏感规则的内容。敏感规则无法识别所有自定义凭据，允许目录中不要存放秘密。实际启动配置从快照单独派生，关闭自动更新和会话恢复。宿主的代理、SSH Agent、历史、桌面自启动和 tmux 套接字不会传入。临时状态在 `$XDG_RUNTIME_DIR/dotfiles-sandbox`。

[配置文件](../.config/sandbox/config.toml) 定义每实例 CPU、内存和任务数，终端为 200%、2 GiB、256，图形为 400%、4 GiB、512，均禁止 core dump。资源上限由 systemd 用户 scope 实施。多实例时会检查宿主可用内存和负载，按需警告。Firejail 创建进程、IPC 和网络空间，Bubblewrap 按白名单挂载最终文件系统，进入目标程序前验证命名空间、权限、seccomp、目录身份和读写标志。程序仍与宿主共享内核，适合常规软件实验。

### 图形桌面

在宿主 Hyprland 会话中运行 `sandbox --gui`。启动器通过 `start-hyprland` 加载[沙箱专用配置](../.config/sandbox/desktop/hyprland.lua)，复用[外观模块](../.config/hypr/modules/look_and_feel.lua)的布局、圆角和动画，背景为纯色 `#1e1e2e`。内层不加载宿主自启动项。启动时会检查内层配置错误，检查失败时停止启动。

只有受信任的显示层连接宿主 Wayland。应用在 Firejail 内启动，只能连接本实例的显示服务，使用独立的 X11 认证凭据。应用无法访问宿主或内层 Hyprland 控制套接字、原始输入设备、音视频设备和宿主总线。

默认图形模式使用 Mesa，按名称选择第一个可读写的 AMD 或 Intel 渲染节点（`amdgpu`、`i915` 或 `xe`）。显示层和应用都能访问这个节点和筛选后的只读显卡信息，无法打开 `/dev/dri/card*`。开放渲染节点会增加应用可调用的内核驱动接口。没有兼容设备或希望禁用 GPU 时，显式使用 `sandbox --gui --software`。此时 Weston 承载外层窗口，Sway 管理内层窗口和工作区。普通终端不开放 GPU。

两种模式都需要 Xwayland、xorg-xprop、wl-clipboard、Fcitx5 及中文插件、Kitty、Rofi 和 Dolphin。用 `sandbox --check --gui` 检查默认桌面。仅软件模式额外需要 Weston 和 Sway。可使用系统安装的版本，也可运行以下脚本从 Arch 镜像下载，按本机 pacman 同步数据库校验后展开到 `~/.cache/dotfiles-sandbox/gui`。系统升级后若库版本不匹配，请关闭实例并重新同步。

```bash
python3 -IB scripts/sync-sandbox-desktop.py
sandbox --check --gui --software
```

宿主 [快捷键模块](../.config/hypr/modules/sandbox.lua) 同时核对活动窗口 PID、进程名称、启动时间和启动器登记。窗口失焦或消失后恢复宿主快捷键。Ctrl+Shift+Esc 可在当前焦点周期紧急恢复。新安装后若快捷键未生效，用 `hyprctl configerrors` 查看配置错误。

| 按键 | 内层动作 |
| --- | --- |
| Alt+Enter / Space / E | Kitty / Rofi / Dolphin |
| Alt+Q | 关闭窗口 |
| Alt+Backspace | 退出内层桌面 |
| Alt+H/J/K/L | 切换焦点 |
| Alt+Shift+H/J/K/L | 交换相邻窗口 |
| Alt+1 到 Alt+0 | 工作区 1 到 10 |
| Super+Space | 切换拼音 |

### 系统网络部署与回退

离线终端、文件交换和离线 GUI 可独立使用。联网与实验组需要 iproute2、nftables、iptables 的 nft 后端、UFW 和下面的系统服务。安装器以普通用户运行，先检查实际路由、文件摘要和规则。在确认本机变更范围后才使用 apply。不要对仓库脚本直接运行 sudo。

```bash
python3 -IB scripts/install-sandbox-network.py preview
python3 -IB scripts/install-sandbox-network.py apply
python3 -IB scripts/install-sandbox-network.py check
```

安装器将文件复制到 root 独占的临时目录，逐一比对 SHA-256，再执行受保护副本。部署目录为 `/usr/local/lib/sandbox-network`。只安装一个系统单元 `/etc/systemd/system/sandbox-network.service`，不开机自启。

每次开机后首次使用 `--online`、`--lan` 或 `--group`（包括相应的 `--check`）时，启动器请求管理员验证以启动 `sandbox-network.service`。图形会话使用系统验证弹窗，纯终端使用 `sudo -k`。取消时终止此次启动。普通离线终端、文件交换和离线桌面均无需授权。

- 授权前没有监听入口。服务启动后自行创建本地 Unix 套接字 `/run/sandbox-network/control`，归安装用户所有，权限为 `0600`。最后一个网络实例退出时回收临时网卡、网桥和防火墙规则。管理进程持续运行到关机或手动停止，空闲时等待请求，异常退出后由 systemd 尝试重启。注销和锁屏不会撤销授权。
- 该权限按系统账号授予。服务运行期间，同账号进程可连接本地接口，也能通过启动器申请网络。服务检查连接方 UID、降权状态、进程和网络命名空间，仅受理固定字段的请求，不能区分同一账号下的不同操作者。root 进程保留管理网络、进入命名空间和核实进程身份所需的权限，并使用 `CAP_CHOWN` 设置本地接口的所有者。
- 关闭网络实例后，执行 `sudo systemctl stop sandbox-network.service` 可停止服务并撤销本次授权。下次联网会重新验证。用 `systemctl status sandbox-network.service` 查看状态，首次授权后空闲时仍显示 active。安装器 check 不触发授权。
- 出口网卡如 `sb-ext1`，使用 10.231.0.0/16 中的 /30。实验网桥如 `sb-br1`，使用 10.232.0.0/16 中的 /24。端口 `sb-p1g1` 表示实例槽位 1 接入组 1。检测到同前缀设备时拒绝启动。
- 物理网卡不加入网桥。存在外部出口时启用对应接口的 IPv4 转发，并在 iptables FORWARD 插入指定接口对的例外，反向仅允许已建立和关联流量。nftables 的 inet 和 bridge 专用表 `sandbox_network` 负责目标过滤和 NAT。UFW 默认转发策略保持不变。宿主服务和其他虚拟网段不属于授权出口。禁用实例外部 IPv6。
- 服务定期检查物理默认出口和直连网段，变化或出现地址冲突时断开网络，需要重启受影响实例。最后一个外部实例退出时恢复对应转发设置。排查时使用 `journalctl -u sandbox-network.service`、`ip -br link` 和安装器 check。

升级前关闭网络实例。安装器会备份旧版部署，移除旧的 `sandbox-network.socket` 单元。也支持从更早的 `dotfiles-sandbox.service` 迁移。新备份在 `/var/lib/sandbox-network`，`latest` 指向最近一次实际变更前的状态。重复部署相同版本不会覆盖该备份。使用与部署一致的仓库版本回退。首次安装的回退会移除新单元及程序，旧版迁移的回退会恢复旧服务和原来的启用状态。用户配置、依赖缓存和交换文件独立保留。

```bash
python3 -IB scripts/install-sandbox-network.py restore
```

## 验收

```bash
sandbox --check
sandbox --check --share
sandbox --check --group lab
sandbox --check --online --lan --group lab
sandbox --check --gui --online --share --group lab
```

PASS 表示通过，FAIL 表示检查失败或无法完成，WARN 提示数据传输或资源风险，SKIP 表示所选权限未授权对应探测。仅 `--check --online` 会主动解析 `www.baidu.com` 并建立 443 端口 TCP 连接。检查局域网权限时不主动探测家中其他设备。

| 测试入口 | 范围 |
| --- | --- |
| `python3 -B -m unittest discover -s tests` | 全仓回归，包括 32 种参数和策略组合、快照、错误阻断、快捷键恢复模拟与安装失败恢复 |
| `bash tests/sandbox-live.sh` | 实例重名、实际文件交换和强制结束启动器后的清理 |
| `python3 -IB tests/sandbox-groups-live.py` | 四个 Firejail 实例和 15 条组内、跨组 TCP 路径 |
| `bash tests/sandbox-vm/run.sh` | 无外接网卡的临时 QEMU，使用本机同版本内核、只读 /usr、cpio 和 9p，在内存根目录验证受控网络矩阵及回退。服务控制由测试替代，网络与文件操作真实执行 |
