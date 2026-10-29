# 桌面会话恢复

## 范围与依据

2026-10-29：用户批准寻找现成工具，以 Chrome 和 Kitty/tmux 为主，附加 Zathura；复杂 dwindle 布局允许近似还原。随后明确允许更换既有 tmux/壁纸机制，并允许 Zathura 不恢复文档。继续使用现有机制是本次实现选择，不再是用户的硬约束。没有自研窗口恢复引擎，也没有迁移到 Omarchy 桌面。

采用 [omarchy-last-session](https://github.com/asmyshlyaev177/omarchy-last-session)，固定提交 `51b723c1ced497ee74c2074958234e7ecabbbde4`，MIT，Python 标准库。桌面为 Arch Linux、Hyprland 0.56.2-4 / Lua、Kitty 0.49.2-1、Chrome 156.0.8078.73-1、Zathura 2026.10.23-2。

| 应用 | 恢复职责与边界 |
| --- | --- |
| Chrome | Chrome 自身恢复普通窗口及标签页；工具以标题匹配，把多个窗口移回保存的工作区。相同标题、页面标题变化会降低匹配可靠性；无痕窗口不作为持久会话。 |
| Kitty/tmux | 工具恢复 Kitty 工作区和 tmux 启动命令；现有 resurrect/continuum 恢复 tmux 内部内容。已验证 `new-session -A -s main` 这类用法。启动后切换到其他 tmux session，工具仍可能重放旧的启动目标，不能承诺任意多会话映射。 |
| Zathura | 恢复应用及工作区；不要求当前文档。命令行带文件名时上游可能重新打开它；应用内后来打开或切换的文档不保证恢复。 |
| 壁纸 | 继续由现有 Waypaper 恢复模块处理。 |

Chrome 并非只能恢复最后一个窗口。Google 官方说明要求使用整体 Exit，逐个关窗会影响多窗口恢复：[Chrome 官方说明](https://chrome.googleblog.com/2010/03/tip-always-restoring-tabs.html)。本工具在恢复命令上添加 `--restore-last-session`，无需为了本功能改写 Chrome 的“启动时”选项；手动启动时也想恢复，可在 Chrome 设置中开启“继续浏览上次打开的网页”。

参考 [ArchWiki Chromium](https://wiki.archlinux.org/title/Chromium) 的独立 `--user-data-dir` 方法隔离测试；参考 [ArchWiki Hyprland](https://wiki.archlinux.org/title/Hyprland) 的 Lua 启动事件，避免配置重载再次拉起应用。本机继续使用已有会话管理，不引入 uwsm。

## 安装与运行

```sh
bash ~/.dotfiles/install-desktop-session.sh
```

安装器只下载固定提交至 `~/.local/share/desktop-session/upstream`，链接本功能 INI、两个用户单元和既有脚本目录，执行 daemon-reload；不关闭或恢复当前应用，不执行整套 dotfiles 安装。不自动更新上游；升级时重新核实 Lua API、Chrome 会话和退出时序。

依赖本机已有的 `hyprland-session.target`、tmux 服务及插件。新机器应先按 README 的会话依赖说明完成部署。`autostart.lua` 调用 `desktop-session.sh boot`，导入本会话的图形环境，先恢复，再启动自动保存。首次没有快照时仍打开原来的 Kitty/main；主动保存的空桌面不会强行打开 Kitty。缺少安装依赖时保留 Kitty 启动并报错。

桌面位置变化触发保存；标题等变化每 30 秒保存。窗口消失后等待 10 秒，避免短暂关闭过程覆盖完整桌面。上游守护进程启动后先等待 90 秒；这段时间依靠旧快照，正常退出入口仍会立即保存。

正常退出使用 `Alt+Backspace`。需要最终快照的重启或关机使用：

```sh
~/.local/bin/scripts/desktop-session.sh reboot
~/.local/bin/scripts/desktop-session.sh poweroff
```

它们先停止自动保存，再调用上游 shutdown 保存最终快照、整体 SIGTERM Chrome，最后请求退出/重启。脚本用本会话标记避免重复保存已经关闭的桌面；请求被拒绝时重新启用自动保存，但 Chrome 此时已退出，可以手动重新打开，最终快照副本仍保留。缺少可选工具时退出入口会报错提示并执行普通退出。**直接 `systemctl reboot`、外部电源菜单、异常断电没有此最终保存步骤，只能依赖最近一次自动快照。** 本次未更改系统电源键或外部菜单。

## 状态、诊断与回退

配置：`~/.config/omarchy/last-session.ini`。快照：`${XDG_STATE_HOME:-~/.local/state}/omarchy-last-session`，目录 0700、文件 0600；包含窗口标题和重放命令，不纳入 Git。`session.json` 为自动快照，`last-shutdown.json`、`last-restore.json` 为上游保留副本。恢复前校验 JSON；损坏时不启动自动保存，避免立即覆盖。

上游会在启动尚未运行的 Chrome 前把相应 profile 的 `Preferences` 中 `profile.exit_type` 改成 `Normal`，以允许会话恢复；不是进程内存恢复，也不保证崩溃后的未保存内容。使用独立 `--user-data-dir=...` 时只处理该目录。不要把 Chromium 实验参数、网页 URL 或自定义后台模式当成与默认启动完全相同的场景。

```sh
systemctl --user status desktop-restore.service desktop-autosave.service
journalctl --user -u desktop-restore.service -u desktop-autosave.service
```

日志可能包含窗口标题，只在本机排障。不要上传私人快照或完整日志。恢复失败时先停止 autosave，再检查状态副本和日志；人工重试上游 `restore` 可能重复打开窗口。`restore --login` 每个 Hyprland 实例只尝试一次，配置 reload 不会再次执行启动事件。

回退：停止两个服务，将 `autostart.lua` 中 `desktop-session.sh boot` 改回 `kitty -e tmux new-session -A -s main`，将 Alt+Backspace 改回普通 Hyprland 退出。保留快照和依赖目录以便恢复；不需要删除 Chrome、tmux 或壁纸数据。

## 验证与交付状态

- 上游 unittest：522 项运行，1 项跳过，其余通过（固定提交）。
- 独立嵌套 Hyprland、独立 D-Bus、Chrome profile、tmux socket：两个 Chrome 窗口分别在工作区 2/4，Kitty/tmux 在 6，空白 Zathura 在 8；保存、退出、恢复后数量、两个网页内容与工作区对应关系均通过。再次 `restore --login` 没有重复窗口。
- 第一次携带网页 URL 的 Chrome 测试发现 URL 会影响恢复后的活动标签及标题，已记录为启动参数限制；第二次用正常不带 URL 的启动方式验证通过。隔离测试的 Chrome 子进程未被父进程回收时，上游会报告其退出等待超时，窗口实际已经关闭；这不等同于真实会话中的退出失败。
- 本机部署通过：固定提交已安装，两个用户单元校验通过且 active；首次激活保存了当前四个窗口，激活前后窗口标识不变，快照权限 0600，Hyprland 无配置错误。
- 新增衔接脚本：实际调用已安装上游，在隔离桌面验证最终快照保存于 Chrome 退出之前；模拟重启请求被拒绝后按顺序重启 autosave；损坏 JSON 拒绝恢复且原文件保留。Shell 语法与 Git 空白检查通过。
- 自动保存持续写入通过：首次激活后守护进程完成初始等待，`saved_at` 更新，快照仍为四窗口，状态目录权限 0700。
- 真实整机重启、双屏/热插拔、复杂平铺精确度、tmux 冷启动内容：未执行，待用户验收。不能将上述隔离测试视作这些检查已经通过。

详细筛选历史暂存在仓库根目录 `desktop-restore-investigation.tmp.md`，按用户要求保留、不提交；长期有效决定以本文件为准。隔离测试及候选源码位于 `/tmp/desktop-restore-*`，不保证重启后保留。
