# 原生 hypr-persist 桌面恢复试用

当前采用 AUR 包与 Hyprland 登录自启。原 omarchy-last-session 和定制关机服务已退役。[当前配置](.config/hypr/hypr-persist.toml)

## AUR 替代包试用

2026-11-20，在嵌套 Hyprland 0.57.2 中试用 `hypr-persist 0.1.2-1`。从 AUR 配方构建，源码 SHA-256 校验通过，使用本机 LLVM 链接器。试用程序从临时目录运行，使用独立的 Chrome 157 资料、快照和 D-Bus。两扇 Chrome 窗口分别显示测试页 A、B。用同一份正常退出后的资料做对照，Chrome 单独启动能恢复两张测试页。[AUR 包](https://aur.archlinux.org/packages/hypr-persist)

| 场景 | 观察结果 |
| --- | --- |
| 自动保存与排除规则 | 快照包含 Zathura 和两扇 Chrome 的工作区，排除了 Kitty。 |
| 从完整快照恢复，默认布局 | A 原在 2、B 原在 4。工具报告恢复 3/3，实查只剩 B 在 2，A 没有出现。 |
| 关闭布局和尺寸恢复 | A 原在 2、B 原在 4 时成功。保持打开顺序，改成 A 原在 4、B 原在 2，再次恢复仍是 A 在 2、B 在 4。 |
| Chrome 先退出，保存进程随后收到 SIGTERM | 最后一次写入把包含三扇窗口的快照覆盖为只有 Zathura。上面两次布局对照均使用提前保留的完整快照。 |
| 模拟准备关机、随后取消 | 准备期间仍会写入窗口变化，取消后也能记录新的工作区。试用进程没有申请 logind 延迟锁。 |

此次复现的是窗口退出与保存的先后顺序，测试未重启整机。原生试用期间使用包自带的退出保存行为。
