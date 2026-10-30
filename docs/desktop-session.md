# 桌面会话恢复

## 范围与依据

2026-10-29：用户批准寻找现成工具，以 Chrome 和 Kitty/tmux 为主，附加 Zathura；复杂 dwindle 布局允许近似还原。随后明确允许更换既有 tmux/壁纸机制，并允许 Zathura 不恢复文档。继续使用现有机制是本次实现选择，不再是用户的硬约束。没有自研窗口恢复引擎，也没有迁移到 Omarchy 桌面。

2026-10-29 至 10-30，用户确认实际重启恢复成功，要求改用普通 `reboot` / `shutdown -h 0`，补齐新机器配置部署并清理临时记录；进一步明确机器自己的 Hyprland target 和 tmux 服务不需要克隆。本次按此决定接入 logind，服务绑定标准 graphical-session.target，不接管本机自定义 target 或 tmux 单元。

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

`install.sh` 已自动调用这个独立安装器，因此新机器按 `install-packages.sh` → `install.sh` 部署即可。软件包清单显式包含 `python-gobject`，用于接收 logind 通知。安装器下载固定提交至 `~/.local/share/desktop-session/upstream`，链接本功能 INI、三个用户单元和既有脚本目录，执行 daemon-reload；不关闭或恢复当前应用，不自动更新上游。升级时重新核实 Lua API、Chrome 会话和退出时序。

不需要克隆 `hyprland-session.target` 或 tmux 用户服务。恢复与监听服务以 `BindsTo` 拉起 systemd 自带的 `graphical-session.target`（该标准 target 禁止直接手动 start）；机器自己的 tmux 单元继续由 continuum 生成/管理，已有单元不覆盖。首次加载 `.tmux.conf` 时 TPM 安装插件，因此新机器首次启动仍需联网完成插件初始化。

`autostart.lua` 调用 `desktop-session.sh boot`，导入本会话图形环境，先确保关机监听器持有延迟锁，再恢复并开始自动保存。首次没有快照时仍打开 Kitty/main；主动保存的空桌面不会强行打开 Kitty。缺少安装依赖时保留 Kitty 启动并报错。部署配置不复制 Chrome profile、私人桌面快照、tmux 记录或壁纸素材。

桌面位置变化触发保存；标题等变化每 30 秒保存。窗口消失后等待 10 秒，避免短暂关闭过程覆盖完整桌面。上游守护进程启动后先等待 90 秒，这段时间依靠旧快照。系统关机保留最近自动快照，因此标题和浮动几何可能落后一个保存周期，关机前不足 10 秒刚关闭的窗口也可能重新出现；不承诺关机瞬间的全部状态。Alt+Backspace 是主动退出入口，仍会先立即保存当前桌面。

正常退出仍使用 `Alt+Backspace`。重启或关机直接使用系统命令，无需别名或包装命令：

```sh
reboot
shutdown -h 0
```

`desktop-shutdown.service` 订阅 logind 的 `PrepareForShutdown`，并持有 `shutdown:delay` 延迟锁。收到通知后停止自动保存，保留 `session.json` 原样，并原子复制到 `last-shutdown.json`，然后释放锁让系统继续。这里调用 `freeze`，**不再枚举正在关闭的窗口或调用上游 shutdown**。Chrome 也监听同一关机信号，可能已经自行退出；延迟锁不提供应用之间的执行顺序。Alt+Backspace 的主动退出仍使用上游 shutdown，先保存再整体退出 Chrome。

普通 `systemctl reboot/poweroff` 及通过 logind 关机的菜单也走冻结路径；不改写 `/usr/bin/reboot`、`shutdown` 或 shell alias。机制依据：[systemd inhibitor 文档](https://systemd.io/INHIBITOR_LOCKS/)、[login1 API](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html)。本机 systemd 262 的非强制兼容命令优先调用 logind，不能套用旧版 root 直接绕过 logind 的行为。

监听器读取本机 `InhibitDelayMaxUSec`，保留 0.5 秒余量；不修改系统全局延迟配置。冻结超时会杀死本次操作进程组，再释放锁。没有有效自动快照（包括首次安装尚未保存）时明确报错，保留既有副本，不临时生成可能缺少 Chrome 的快照。取消关机后重新取得延迟锁、清除本会话准备标记并恢复自动保存；Chrome 若已退出，需要手动重开。重复通知不会重复覆盖备份。旧的脚本 `reboot/poweroff` 子命令已移除。

强制重启、忽略 inhibitor、logind 不可用时的底层关机或断电仍只能依赖最近的自动快照。关机监听仅处理 shutdown，不拦截睡眠或休眠。

## 状态、诊断与回退

配置：`~/.config/omarchy/last-session.ini`。快照：`${XDG_STATE_HOME:-~/.local/state}/omarchy-last-session`，目录 0700、文件 0600；包含窗口标题和重放命令，不纳入 Git。`session.json` 为自动快照，`last-shutdown.json` 为冻结或主动退出时保留的副本，`last-restore.json` 为上游恢复前副本。恢复前校验 JSON；损坏时不启动自动保存，避免立即覆盖。

上游会在启动尚未运行的 Chrome 前把相应 profile 的 `Preferences` 中 `profile.exit_type` 改成 `Normal`，以允许会话恢复；不是进程内存恢复，也不保证崩溃后的未保存内容。使用独立 `--user-data-dir=...` 时只处理该目录。不要把 Chromium 实验参数、网页 URL 或自定义后台模式当成与默认启动完全相同的场景。

```sh
systemctl --user status desktop-restore.service desktop-autosave.service desktop-shutdown.service
systemd-inhibit --list
journalctl --user -u desktop-restore.service -u desktop-autosave.service -u desktop-shutdown.service
```

日志可能包含窗口标题，只在本机排障。不要上传私人快照或完整日志。恢复失败时先停止 autosave，再检查状态副本和日志；人工重试上游 `restore` 可能重复打开窗口。`restore --login` 每个 Hyprland 实例只尝试一次，配置 reload 不会再次执行启动事件。

回退本次关机接入：停止 `desktop-shutdown.service`，移除 boot 中启动它的调用；自动保存仍可使用，普通关机退回最近自动快照。完全回退桌面恢复则停止三个服务，将 autostart 的 boot 改回 Kitty/main，将 Alt+Backspace 改回普通退出。保留机器原有会话生命周期配置和私人状态；不需要删除 Chrome、tmux 或壁纸数据。

## 验证与交付状态

- 上游 unittest：522 项运行，1 项跳过，其余通过（固定提交）。
- 独立嵌套 Hyprland、独立 D-Bus、Chrome profile、tmux socket：两个 Chrome 窗口分别在工作区 2/4，Kitty/tmux 在 6，空白 Zathura 在 8；保存、退出、恢复后数量、两个网页内容与工作区对应关系均通过。再次 `restore --login` 没有重复窗口。
- 第一次携带网页 URL 的 Chrome 测试发现 URL 会影响恢复后的活动标签及标题，已记录为启动参数限制；第二次用正常不带 URL 的启动方式验证通过。隔离测试的 Chrome 子进程未被父进程回收时，上游会报告其退出等待超时，窗口实际已经关闭；这不等同于真实会话中的退出失败。
- 本机部署通过：固定提交已安装，两个用户单元校验通过且 active；首次激活保存了当前四个窗口，激活前后窗口标识不变，快照权限 0600，Hyprland 无配置错误。
- 新增衔接脚本：实际调用已安装上游，在隔离桌面验证最终快照保存于 Chrome 退出之前；模拟重启请求被拒绝后按顺序重启 autosave；损坏 JSON 拒绝恢复且原文件保留。Shell 语法与 Git 空白检查通过。
- 自动保存持续写入通过：首次激活后守护进程完成初始等待，`saved_at` 更新，快照仍为四窗口，状态目录权限 0700。
- 上一版真实整机重启恢复：用户已确认成功；没有据此扩展宣称双屏热插拔、复杂平铺精确度等额外场景通过。
- 本次新增测试：`python -m unittest discover -s tests -v`，5 个私有 D-Bus 集成测试通过。覆盖真实 Unix fd 的获取/释放、重复通知、取消后重新取锁与 resume、保存失败、超时杀死后代避免晚写、已进入关机时拒绝捕获、总线断开退出以便 systemd 重启。测试总线没有关机方法，未触发本机实际关机。
- 本次三个单元静态校验、Shell 语法检查通过。普通系统关机路径的真实重启仍需用户下一次验收；新机器的完整发行版安装未执行，不把安装器检查当作整机部署成功。
- 2026-10-30 本机运行检查通过：三个功能服务及标准 graphical-session.target 均 active；logind 中存在唯一 `dotfiles-desktop-session / shutdown / delay` 锁；功能单元均链接到仓库，原有 tmux 服务和自定义 Hyprland target 仍是本机普通文件；Hyprland 配置无错误。

### 2026-10-30：普通重启丢失 Chrome 的修复

用户报告普通重启仅恢复 tmux/Zathura，并确认 Chrome 在执行重启前一直打开。上次关机 04:13:30 UTC 日志显示仅保存两个窗口；`last-shutdown.json` 和 `last-restore.json` 都没有 Chrome，本次启动日志也没有尝试启动 Chrome。因此失败发生在快照采集，而非 Chrome 启动阶段。Chrome profile 留下 `SessionEnded` 状态；后续只读检查确认 Google Chrome 与本功能同时持有关机延迟锁，与 [Chromium 的 logind 退出实现](https://issues.chromium.org/issues/558321023) 一致。

根因是上一版把“延迟系统关闭”误当作“先于应用执行保存”：Chrome 先处理关机信号时，再采集当前窗口会覆盖掉它。修复将系统关机改为冻结已有自动快照，复用上游窗口消失后的 10 秒保护期；主动 logout 的立即保存行为保留。窗口匹配和恢复仍由固定版本上游负责。

新增五个文件回归用例，覆盖 Chrome 已退出时仍保留其记录、重复冻结、缺失/损坏文件保护、空桌面、停止守护进程失败，以及备份权限和临时文件清理。连同私有 D-Bus 测试共十项通过。真实修复后的重启仍待用户验收。检查恢复操作前发现 Chrome 已被打开，自动恢复尝试未执行；当前自动快照已重新包含 Chrome，未额外启动浏览器或修改其 profile。

选型曾核查九个候选项目；最终采用具有当前 Lua 接口且通过多窗口实测的固定版本。长期有效决定、限制和验证结果已归档于本文。按用户要求已清理旧临时调查文档；上一轮 `/tmp/desktop-restore-*` 测试源码与数据在重启后已不存在。新的回归测试纳入 `tests/`，其私有总线和临时目录在测试结束时释放；本次生成的 Python 缓存已清理。
