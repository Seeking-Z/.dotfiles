# 待办：将 omarchy-last-session 纳入 Arch 包管理

**状态：替代包试用完成，正式桌面继续使用 omarchy-last-session。** 包管理迁移待实施。目标是让桌面恢复工具随日常系统升级获取新版本，并由 pacman 记录已安装的版本和文件。

## 现状

配置安装脚本将上游固定在提交 `51b723c`，克隆到 `~/.local/share/desktop-session/upstream/`，再应用 Chrome 启动器视频驱动兼容补丁。自动保存服务和登录恢复脚本直接运行该目录里的程序。系统升级不会更新这份源码。[安装脚本](install-desktop-session.sh) · [兼容补丁](patches/desktop-session/chrome-video-driver.patch) · [自动保存服务](.config/systemd/user/desktop-autosave.service) · [登录恢复脚本](.local/bin/scripts/desktop-session.sh)

## AUR 替代包试用

2026-11-20，在嵌套 Hyprland 0.57.2 中试用 `hypr-persist 0.1.2-1`。从 AUR 配方构建，源码 SHA-256 校验通过，使用本机 LLVM 链接器。试用程序从临时目录运行，使用独立的 Chrome 157 资料、快照和 D-Bus。两扇 Chrome 窗口分别显示测试页 A、B。用同一份正常退出后的资料做对照，Chrome 单独启动能恢复两张测试页。[AUR 包](https://aur.archlinux.org/packages/hypr-persist)

| 场景 | 观察结果 |
| --- | --- |
| 自动保存与排除规则 | 快照包含 Zathura 和两扇 Chrome 的工作区，排除了 Kitty。 |
| 从完整快照恢复，默认布局 | A 原在 2、B 原在 4。工具报告恢复 3/3，实查只剩 B 在 2，A 没有出现。 |
| 关闭布局和尺寸恢复 | A 原在 2、B 原在 4 时成功。保持打开顺序，改成 A 原在 4、B 原在 2，再次恢复仍是 A 在 2、B 在 4。 |
| Chrome 先退出，保存进程随后收到 SIGTERM | 最后一次写入把包含三扇窗口的快照覆盖为只有 Zathura。上面两次布局对照均使用提前保留的完整快照。 |
| 模拟准备关机、随后取消 | 准备期间仍会写入窗口变化，取消后也能记录新的工作区。试用进程没有申请 logind 延迟锁。 |

此次复现的是窗口退出与保存的先后顺序，整机未重启。按当前需求，不采用该版本替换正式服务。

## 包管理迁移

1. 重新查询 Arch 官方仓库和 AUR。上次查询时未找到对应包。若仍需自建，评估用 `PKGBUILD` 构建本地包，以及日常更新如何发现上游新提交并触发重建。单次 `pacman -U` 只解决安装登记。
2. 核对新版上游是否已包含 Chrome 兼容修复，再决定是否在构建时应用补丁。让用户服务和脚本调用包提供的程序。
3. 用已有配置和快照验证自动保存、登录恢复及 Chrome 窗口归位。确认新入口可用后，再处理旧源码目录。

TPM 沿用官方文档的 Git 克隆安装方式，tmux 插件继续由 TPM 管理。审查第 7 条的自定义快照目录问题另行暂缓。[TPM 安装说明](https://github.com/tmux-plugins/tpm#installation) · [审查报告](docs/review-2026-11-19.md)
