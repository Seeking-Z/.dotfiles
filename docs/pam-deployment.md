# PAM 的独立检查、应用和恢复

[`scripts/install-pam.py`](../scripts/install-pam.py) 仅操作 `/etc/pam.d/system-auth`。默认只读，普通 [`install.sh`](../install.sh) 不调用它。工具使用 Linux 文件接口和 Python 标准库；没有安装其他依赖或修改认证策略的行为。

## 检查候选

在仓库根目录运行：

```sh
python3 scripts/install-pam.py check
```

输出目标路径、备份位置、内容差异、权限摘要以及 `Current fingerprint` 和 `Candidate fingerprint`。指纹覆盖内容、所有者、权限和扩展属性，不只是文件内容的 SHA-256。仓库文件的所有者和权限不会部署到系统，候选继承当前系统文件的元数据。

检查会拒绝明显不完整或不受支持的候选规则、符号链接和特殊文件。规则形状检查只针对当前仓库的单行格式，不是通用 PAM 配置解析器，也不能证明登录、sudo、锁屏或自定义模块可用。应结合本机现有差异审阅认证行为；语法依据见 [Linux-PAM 配置说明](https://man.archlinux.org/man/pam.d.5.en)。

## 显式应用

应用前准备好仍可使用的 root 会话或救援环境。保留原会话直到登录、sudo 和锁屏验证完成；如果认证配置有误，不能把重新获取 sudo 权限作为唯一恢复途径。

使用上一步实际审阅结果中的两个值；下面的占位符不能直接用于执行：

```sh
sudo python3 scripts/install-pam.py apply \
  --expect-current '<Current fingerprint 的 64 位值>' \
  --expect-candidate '<Candidate fingerprint 的 64 位值>'
```

工具再次读取当前文件和候选，任何指纹变化都要求重新检查。它在受保护的目标目录中锁定本工具的其他部署，先暂存已核对的候选，保存并校验原文件备份，最后原子替换目标。暂存文件与目标位于同一文件系统，使用 [`os.replace`](https://docs.python.org/3/library/os.html#os.replace)；应用时保留目标的所有者、权限和扩展属性。

唯一备份位置为：

```text
/etc/pam.d/.dotfiles-system-auth.backup/
├── system-auth
└── fingerprint
```

该目录权限为 `0700`，系统应用时归 root 所有。已有备份仅在校验完整、且与当前待替换原文件一致时复用；不同的旧备份会阻止应用，不覆盖、不轮换、不自动删除。内容和元数据已相同的重复应用直接跳过。需要开始一轮不同基线的部署时，先自行确认旧备份的保留或归档方式。

目录锁只协调本工具；其他管理员或包管理器未必使用相同的锁。应用前会再次核对目标是否变化，但应避免与其他 PAM 编辑/升级同时运行。

## 恢复

从保留的 root 会话中检查恢复差异，填入此次恢复检查给出的两个指纹：

```sh
python3 scripts/install-pam.py check-restore
python3 scripts/install-pam.py restore \
  --expect-current '<恢复检查的 Current fingerprint>' \
  --expect-candidate '<恢复检查的 Candidate fingerprint>'
```

如果未在 root 会话中、但 sudo 仍可正常工作，可对上述命令使用 sudo。恢复验证备份指纹，并通过临时文件与原子替换恢复原内容和元数据，保留备份。`check-restore` 不依赖仓库候选文件；它仍要求当前目标为普通文件，缺失目标或目录结构损坏需在救援环境手动处理。

## 错误和验证范围

- 源读取、暂存、权限处理、备份或替换失败，工具退出非零；替换前的失败不会截断目标。备份已完成但替换失败时，会保留原备份，排除故障后可使用仍有效的指纹重试。
- 若替换已经完成而目录同步失败，错误会明确说明已经发生替换；先核对目标和备份，不把非零退出当成“必定未修改”。
- 强制终止可能留下 `.dotfiles-pam-*` 临时目录或不完整备份。后续操作不会使用校验失败的备份；清理前先确认没有在途部署并核对内容。不会自动扩大清理范围。
- 隔离回归覆盖文件操作、权限保留、指纹校验、并发、故障注入和恢复；它没有调用真实 PAM 认证。实际部署仍需验证本机登录、sudo 和锁屏。
