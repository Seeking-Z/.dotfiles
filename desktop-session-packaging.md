# 待办：将 omarchy-last-session 纳入 Arch 包管理

**状态：已挂起。** 恢复讨论时的目标是让桌面恢复工具随日常系统升级获取新版本，并由 pacman 记录已安装的版本和文件。

## 现状

配置安装脚本将上游固定在提交 `51b723c`，克隆到 `~/.local/share/desktop-session/upstream/`，再应用 Chrome 启动器视频驱动兼容补丁。自动保存服务和登录恢复脚本直接运行该目录里的程序。系统升级不会更新这份源码。[安装脚本](install-desktop-session.sh) · [兼容补丁](patches/desktop-session/chrome-video-driver.patch) · [自动保存服务](.config/systemd/user/desktop-autosave.service) · [登录恢复脚本](.local/bin/scripts/desktop-session.sh)

## 恢复讨论时

1. 重新查询 Arch 官方仓库和 AUR。上次查询时未找到对应包。若仍需自建，评估用 `PKGBUILD` 构建本地包，以及日常更新如何发现上游新提交并触发重建。单次 `pacman -U` 只解决安装登记。
2. 核对新版上游是否已包含 Chrome 兼容修复，再决定是否在构建时应用补丁。让用户服务和脚本调用包提供的程序。
3. 用已有配置和快照验证自动保存、登录恢复及 Chrome 窗口归位。确认新入口可用后，再处理旧源码目录。

TPM 沿用官方文档的 Git 克隆安装方式，tmux 插件继续由 TPM 管理。审查第 7 条的自定义快照目录问题另行暂缓。[TPM 安装说明](https://github.com/tmux-plugins/tpm#installation) · [审查报告](docs/review-2026-11-19.md)
