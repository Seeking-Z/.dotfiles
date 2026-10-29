# Dotfiles 剩余问题修复方案 v2

- 方案日期：2026-10-28（UTC）；实施更新：2026-10-29（UTC）。状态：**用户已授权 v2，7 项代码/文档修复及隔离验证完成；F06 真实图形验收待执行，F07 暂缓**。
- 范围：记录审查报告剩余的 8 项发现；当前拟实施 6 项 P2（F04–F06、F08、F10、F11）和 1 项 P3（F09），F07 按用户决定暂缓。问题证据与初审位置以 [审查报告](DOTFILES_REVIEW.md) 为准。
- 已有基线：[P1 计划](DOTFILES_P1_PLAN.md)对应的修复及安装范围提示已经完成；本方案保留这些改动。工作区尚未提交。
- 授权记录：用户在确认 F07 暂缓后以“go”批准 v2 实施，范围为其余 7 项修复。代码修复、隔离验证与真实机器部署分别记录状态。
- 用户补充约束：本机用户路径不得硬编码用户名、主目录或 UID；通过 `$HOME`、适用的 XDG 变量、应用路径 API 或 systemd 路径占位符确定。按配置文件实际支持的展开方式实现，不假设所有格式都能直接展开 `$HOME`。
- v2 决定记录：用户考虑到后续版本将由 Hyprland 自行管理会话，要求 F07 暂不纳入仓库。本版撤销 v1 新增和部署自定义 target 的建议，保留当前本机文件及手动启停配置，接受旧版本新机器部署仍需额外会话配置的暂时缺口；此决定未被后续“go”改变。

## 实施顺序与交付单位

| 顺序 | 问题 | 交付结果 | 主要文件 |
| --- | --- | --- | --- |
| 1 | F04、F11 | 查询失败保留清单；恢复安装固定输入且 hook 不改写它 | 两个包管理脚本、包清单 hook、相关测试 |
| 2 | F05 | 保留继承的 SSH agent，仅在缺省时提供本机路径 | `.zshenv`、`.bashrc` |
| 3 | F06 | 按官方方式启动 Polkit 用户服务，核实显示环境 | Hyprland 自启动模块；F07 暂缓 |
| 4 | F08、F10 | 补齐 Neovim 工具与解析器的可重建流程 | Mason/Treesitter 配置、部署说明、安装入口提示 |
| 5 | F09、交付说明 | 修复规范导航，更新部署步骤、状态和验收记录 | `README.md`、`install.sh`、审查报告 |

F04/F11 必须共同验证。F06 在现有会话管理方式下验证，不以实施 F07 为前提；旧版本冷启动的 target 缺口保留为已知限制。Shell 修复独立。最后统一检查安装说明，防止新增步骤又被笼统的“完成”掩盖。

## 1. F04、F11：包清单写入与恢复安装

### 推荐行为

保留现有用途：平时 pacman 事务后，hook 更新当前机器的显式安装包清单；用户审阅 Git 差异。执行 `install-packages.sh` 时，两份清单暂时作为固定的安装目标，整个安装过程禁止更新器改写它们，结束后也不自动把部分安装结果写回。

只提前读取 AUR 文件虽能避免漏装，却仍可能让失败的安装损坏仓库里的目标清单；只添加 `pipefail` 也无法防止重定向先截断文件。因此采用以下两个相互配合的小改动。

### 更新器：先取得完整结果，再发布

- 文件：[update-packages.sh](.local/bin/scripts/update-packages.sh)。查询和排序显式检查错误，临时文件放在清单所在文件系统；两类查询全部成功后才替换目标，每个文件使用原子重命名。失败输出具体阶段并退出非零。
- 查询外国包改用 pacman 自身的查询能力，减少 hook 对 yay 的依赖。保留现有 `-e` 语义：只导出显式安装的包。`aur.txt` 实际记录非同步仓库包，也可能包含本地构建包；README 说明这点，不把所有条目都保证为可从 AUR 获取。[pacman 查询选项](https://man.archlinux.org/man/pacman.8.en)
- 必须区分“合法空集合”和“查询失败”。本轮已用独立配置及临时本地/同步数据库核实：存在一个官方显式包且没有外国包时，`-Qqen` 返回 0 和包名，`-Qqem` 返回 1 且 stdout/stderr 均为空。因此针对这两个无位置参数的筛选查询，单独接受“退出 1、无输出、无诊断”的空集合结果；其他失败或数据库诊断保留原文件并报错，不能将任意退出 1 都吞掉。实施时将该边界纳入回归。
- 清理本次临时文件，不生成时间戳备份或新增持久历史。若内容相同则跳过替换。
- 一致性边界：保证查询/排序失败时两份原清单都不变，保证单个文件不会暴露半截内容。两个独立文件的重命名不是跨文件掉电事务；替换阶段异常须报错并说明是否已更新其中一份，不宣称整组成功。正常脚本读写由下面的共同锁串行化。

### 安装器与 hook：共同锁和固定输入

- 文件：[install-packages.sh](.local/bin/scripts/install-packages.sh)、[hook](system/pacman.d/hooks/update-dotfiles-packages-list.hook)。安装器在任何 pacman、yay 自举或 AUR 操作之前，取得与更新器相同的锁，并将两份输入复制到本次私有临时目录；所有后续安装只读这些快照。
- 锁使用规范化后的 `packages/` 目录和 `flock`，不新增仓库锁文件或依赖环境变量跨越 sudo/runuser。安装器全程持锁；重复安装请求遇到锁冲突明确失败。文件缺失或不可读在安装任何包前报错；合法空清单明确跳过对应阶段。
- 更新器采用非阻塞取锁。hook 遇到忙锁输出“清单更新已跳过：安装或更新正在进行”，立即返回，避免“安装器等待 pacman、pacman 等待 hook、hook 等待安装器”的死锁。使用单独的锁冲突退出码区分锁忙与真正的锁操作错误。[flock 语义](https://man.archlinux.org/man/flock.1.en)
- 保持现有 hook 的调用入口兼容，避免已部署的旧 hook 因缺少新参数失效。执行包管理子进程时不泄漏锁描述符，锁由父流程持有；中断后随进程结束释放，不遗留暂停标志。
- 任一安装阶段失败即退出，保留仓库目标清单，已成功安装的软件包不自动卸载；修复后可重新执行。成功提示仅在全部非空阶段成功后出现。之后用户可显式运行更新器刷新当前状态。

### 验收

使用临时目录和 pacman/yay/sudo 替身，配合真实 Shell、文件重命名和 `flock`，验证：两类查询分别失败、排序失败、合法空集合、已有清单不变、单文件发布失败提示、重复更新和锁释放。

关键集成场景：官方包安装及 yay 自举分别触发真实更新脚本，hook 立即跳过，传给 yay 的 AUR 条目仍完整；成功、中途失败、取消后源清单均保持原样。另核实本机 pacman 的真实空集合语义。隔离回归不安装真实软件包；真实恢复安装另记结果。

## 2. F05：保留 SSH agent 继承关系

- 文件：[.zshenv](.zshenv)、[.bashrc](.bashrc)。两处采用相同规则：`SSH_AUTH_SOCK` 非空时原样保留；为空或未设置且 `XDG_RUNTIME_DIR` 是可用的绝对目录时，才设置本机 `ssh-agent.socket` 路径；缺少 runtime 目录则不合成路径。
- 本机默认值写为 `"$XDG_RUNTIME_DIR/ssh-agent.socket"`，与用户服务中的 `%t/ssh-agent.socket` 对应，不硬编码 `/run/user/<UID>`。上条“绝对目录”是对变量展开结果的校验，不要求在配置中写死绝对路径；runtime 缺失时也不擅自改到 `$HOME` 下，以免偏离服务实际监听位置。
- 不根据继承路径此刻能否连接擅自切换 agent。转发 socket 和外部 agent 的生命周期由提供者管理。本机默认路径可先配置，再由 systemd 服务创建 socket。
- 不在每次启动 Shell 时启动新 agent；保留已有用户服务的职责。说明 `install.sh` 的 `enable` 只设置后续启动关系，并不等于当前服务已启动。
- 验收：分别用 Bash 和 Zsh 测试继承转发路径、继承其他 agent、空值、本机 runtime 存在、runtime 缺失/非法；断言已有值不变且不会生成 `/ssh-agent.socket`。不连接真实远端或读取密钥。
- 生效：配置已链接的机器在新 Shell 中使用新规则；不更改当前 Shell 的环境。

## 3. F06：修正 Polkit 启动；F07 按用户决定暂缓

- 版本核对补充：本机 `hyprland 0.56.2-4` 包文件列表没有 `hyprland-session.target`，现有 `$HOME/.config/systemd/user/hyprland-session.target` 不属于任何包。因此“已安装 Hyprland”在本机并不能保证该 unit 存在。不过 [最新 Git 版官方 Systemd 文档](https://wiki.hypr.land/configuring/extra/systemd/)已说明集成了自动管理，并要求清理旧自定义 target 和手动启停命令；不能把本机版本的修复推广为所有版本都要维护自定义 target。
- 按版本源码复核：`Hyprland --version` 确认为 `v0.56.2`，提交 `efb50993780079460b0cbed1363e2166a2de1d9f`；不是最新 Git 版。[该版本构建文件](https://raw.githubusercontent.com/hyprwm/Hyprland/v0.56.2/CMakeLists.txt)安装 UWSM 桌面入口，但不提供该 target。本机未安装 `uwsm` 包，当前 PATH 也没有 `uwsm`；普通桌面入口调用 `start-hyprland`，其[对应版本实现](https://raw.githubusercontent.com/hyprwm/Hyprland/v0.56.2/start/src/core/Instance.cpp)是启动和看护 Hyprland 子进程。UWSM 是另行安装和切换启动入口后的可选方案，不是现有包自动具备的运行方式。
- 环境导入与会话 target 管理要区分：[v0.56.2 的 Compositor 源码](https://raw.githubusercontent.com/hyprwm/Hyprland/v0.56.2/src/Compositor.cpp)在有实际会话且未设置 `HYPRLAND_NO_SD_VARS` 时已导入显示环境，并在退出时清理。它不等于自动启停会话 target。F06 实施时核实导入是否成功及其异步时序，再决定是否需要有序补导入，不能描述成当前版本完全没有环境集成。
- 运行态限制：本次工具环境未看到 Hyprland 会话进程或桌面会话变量，因此以上确认的是已安装版本和可用启动入口，不声称已观察到用户真实桌面的进程链。
- F07 本轮不新增、不部署自定义 target，也不删除本机已有 target 或仓库里的手动启停命令。升级到经核实已自动管理会话的版本后，再核对并清理这两处旧配置；不以日期或“最新版”称呼代替能力核查。此项状态是用户选择暂缓，不是已修复。
- F06 修改 [autostart.lua](.config/hypr/modules/autostart.lua)中的代理启动命令，在当前会话管理方式下验证；无需把 target 纳入仓库才能修正命令。
- 若实测需要补充有序环境导入，只导入确有需要的 `WAYLAND_DISPLAY`、`DISPLAY`、`XDG_CURRENT_DESKTOP`、`HYPRLAND_INSTANCE_SIGNATURE`，按是否存在处理；不导入全部 Shell 环境。本机服务包含 `ConditionEnvironment=WAYLAND_DISPLAY`，所以所需环境必须在服务启动前可用。
- 使用发行版提供的用户服务，删除裸 `hyprpolkitagent` 命令；无需复制其二进制或创建 `/usr/bin` 链接。[Hyprland 官方说明](https://wiki.hypr.land/hypr-ecosystem/user/hyprpolkitagent/)明确推荐自启动调用 `systemctl --user start hyprpolkitagent`；对应本仓库 Lua 写法为 `hl.exec_cmd("systemctl --user start hyprpolkitagent.service")`。必要环境导入来自本机 unit 的 `ConditionEnvironment=WAYLAND_DISPLAY` 要求，应核实会话管理器是否已完成，避免重复添加无用步骤。
- 当前保留退出时停止会话 target 的路径及代理已有的 `PartOf=graphical-session.target` 关系。其他独立桌面应用按原配置处理，不引入新的会话管理器。

F06 验收分两层：先验证 Lua 语法及服务启动调用，若增加环境处理则验证顺序和失败行为；再在本机现有会话配置下确认代理服务状态和图形认证对话框。没有真实桌面验收时，只标记配置与隔离测试完成；不声称解决 F07 的旧版本冷部署缺口。

## 4. F08、F10：补齐 Neovim 初始化

### F08：语言服务与格式化器

- 修改 [mason-lspconfig.lua](.config/nvim/lua/plugins/mason-lspconfig.lua)，声明 `lua_ls`、`jsonls`、`cssls`、`bashls` 的 `ensure_installed`。继续使用现有 LSP 配置；`clangd` 和 `clang-format` 由系统 `clang` 包提供，不重复安装 Mason 版本。
- 格式化器复用现有 Mason 命令，在 README 的首次初始化步骤明确执行 `:MasonInstall stylua prettier`，等待安装完成后检查 `:ConformInfo`。这一方案不增加插件或自写异步包管理器，但保留一次明确的手动初始化操作。
- 明确首次启动安装缺少的 LSP 会联网、在用户 Neovim 数据目录写入工具；启动插件不代表安装已完成。断网或安装失败时给出 Mason 状态/日志与重试入口，不宣称语言服务可用。
- 核查声明工具需要的 npm、下载与解压工具能由包清单或其实际依赖提供，只补真实缺口。当前清单已有 `npm`、`clang`，不批量加入重复依赖。

### F10：解析器安装与高亮启动

- 修改 [nvim-treesitter.lua](.config/nvim/lua/plugins/nvim-treesitter.lua)，声明当前配置需要的解析器：`bash`、`c`、`cpp`、`css`、`html`、`javascript`、`json`、`lua`、`markdown`、`markdown_inline`、`scss`、`yaml`。JSONC 复用适用的 JSON 解析器映射，并单独验证注释样例；不声明锁定版本不存在的 `jsonc` 解析器。
- 构建步骤先安装清单中缺少的解析器，再执行必要更新；使用锁定 `main` 版本的 `install`/`update` 接口，并等待异步任务完成、检查实际安装结果和有限超时。保留插件升级后更新解析器的能力，不套用旧分支的 `ensure_installed` 配置。[锁定版本说明](https://raw.githubusercontent.com/nvim-treesitter/nvim-treesitter/4916d6592ede8c07973490d9322f187e07dfefac/README.md)
- README 给已有用户明确的 `:Lazy build nvim-treesitter` 补初始化入口；成功后重新打开文件或重启 Neovim，再验证高亮。不在每次打开缓冲区时下载或编译解析器。
- 启动高亮失败时区分不在支持清单中的文件类型与已声明但缺失/损坏的解析器；后者给一次明确的修复提示，避免静默吞错或每个缓冲区重复刷屏。
- 当前清单已有 `tree-sitter-cli`；实施时核实锁定插件要求的版本、C 编译器、tar/curl 等构建条件。沿用锁文件，不顺便升级插件版本。

### 部署入口与验收

- `README.md` 写清顺序：系统依赖 → 配置部署 → Neovim 插件安装 → 等待 LSP 安装、安装两个格式化器、构建解析器 → 功能检查。`install.sh` 明确提示 Neovim 初始化是后续步骤，给出文档入口；不把配置建链报成工具安装完成。
- 空 Mason/解析器数据目录测试，不借用本机已安装工具来证明冷启动成功。先用本地锁定插件验证声明、缺失提示与失败路径；完整冷启动验证需要联网下载和编译，使用独立 XDG 数据/缓存/状态目录。
- 成功条件：四个 Mason LSP 及系统 clangd 在对应最小项目附加；stylua、prettier、clang-format 实际格式化样例；声明解析器可加载，C++ 等样例出现活动高亮器；重复初始化可正常完成。测试格式化器时显式选择目标格式化器，避免 LSP fallback 掩盖缺失。
- 网络不可用、缺编译器、安装超时分别有可操作错误；未执行联网冷启动时保留“待完整初始化验收”状态，不用静态检查代替。

## 5. F09 与统一文档收尾

- 修正 [README](README.md) 中 3 处失效链接：`agents/` → `.codex/agents/`，两处 `AGENTS.md` → `.codex/AGENTS.md`。同时说明它们是 Codex 个人规范入口及模块，避免误写成不存在的根目录项目规范。
- 更新包安装、hook 暂停刷新、SSH 服务、桌面会话和 Neovim 初始化说明。F04/F11 真正修复并通过回归后，再移除 `install.sh` 中提示包清单仍有已知问题的旧文案。
- 检查 README、方案、报告及新增文档的本地链接；核对安装器的成功、跳过、失败提示与实际行为一致。保留软件包、PAM 与配置部署分开的现有设计。

## 实施、验证与生效边界

- 方案获准后按上面 5 个交付单位逐项实施，补最小回归并更新报告。涉及安装入口时复跑已有入口测试，最终运行受影响的测试集合及差异检查；不重新扫描无关配置。
- 不新增长期配置备份体系。包安装快照只是本次临时输入；用户配置沿用单份 `.bak`；仓库历史继续由 Git 管理。恢复时逐项核对本轮差异，不用全仓库 reset 覆盖现有未提交工作。
- 仓库中部分脚本和配置已被用户目录链接：编辑 Shell/Neovim/Hyprland 源配置后，会在下次相应调用、启动或重载时读取；“尚未运行 install.sh”不等于完全没有后续运行影响。
- 写代码与隔离验证不包含在真实主机安装软件、启停服务、退出桌面或改 PAM。需要真实生效验收时，列明具体步骤和影响，依据届时授权及平台权限执行；不自动提交或推送。
- 方案阶段已核对源码、现存 unit、锁定插件本地说明与相关官方资料，并在临时数据库核实 pacman 的空集合语义。实施阶段执行了离线回归及临时目录中的联网 Neovim 冷启动验证，未变更系统包数据库；具体结果与未执行的真实桌面检查见审查报告。

## 已确认的方案取舍与实施状态

F07 暂不纳入仓库已由用户明确决定。其余 v2 内容已获准：保留日常 hook 自动刷新，仅在恢复安装期间跳过；不增加持久备份；按官方方式启动 Polkit；Neovim 四个 LSP 声明自动安装，两个格式化器保留明确的一次初始化命令，解析器由构建步骤安装。

已修改包管理脚本、两种 Shell 的 agent 继承规则、Polkit 启动命令、Mason/Treesitter 配置、README 及安装入口提示。F07 文件和启停命令保持原样。53 项离线回归通过；联网冷启动发现的 runtime 缓存及文件类型映射问题已修正，相关回归和完整冷启动重跑通过。最终证据统一记录到[审查报告的交付记录](DOTFILES_REVIEW.md)。

实施细节：无需修改 hook 文件即可保持原入口兼容；Neovim 构建后刷新 runtimepath，使首次创建的解析器目录立即可见，并显式注册 `jsonc → json`、`sh → bash`。这些是完成既定冷启动验收所需的修正，没有增加插件或持久备份。
