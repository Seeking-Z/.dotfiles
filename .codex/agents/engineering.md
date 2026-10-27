# 软件设计与实现

本模块负责把有效实施基线中的需求转化为可维护、可验证的软件，适用于新建、修改、重构和排障。需求澄清及档案见 [`requirements.md`](requirements.md)，任务授权和完成条件见 [`workflow.md`](workflow.md)，验证策略见 [`testing.md`](testing.md)，发布与维护见 [`delivery.md`](delivery.md)。小修复只补齐受影响部分；新项目和架构变更应覆盖完整设计路径。

## 共用要求

- 以有效实施基线和可观察的验收条件为依据，让需求、设计决策、实现与验证证据可相互追溯。发现需求矛盾或技术不可行时，给出证据与可行选择，按需求和工作流模块处理决策。
- 拆分和最小化采用 [`principles.md`](principles.md) 的统一标准；设计子模块将其落实为系统、契约和状态边界，实现子模块将其落实到文件、类、函数和变更。
- 复用项目已有合理结构和约定。发现原结构妨碍目标时，说明具体问题并作最小必要调整；不在功能变更中顺手进行无关重构。
- 文档和检查深度与实际变化及失败影响匹配。已有设计可以引用；没有实质决策的局部修改无需新建整套架构文档。

## 子规范

| 情形 | 必须读取的正文 |
| --- | --- |
| 划分任务或职责，设计架构、接口、数据模型，选择技术，调整兼容性或实施重构 | [`engineering/design.md`](engineering/design.md) |
| 编写或修改代码、脚本、构建逻辑，处理错误、状态、并发、资源或性能问题 | [`engineering/implementation.md`](engineering/implementation.md) |
| 设计或修改图形界面、网页、表单、交互流程或面向用户的命令行 | [`engineering/user-experience.md`](engineering/user-experience.md) |
| 新建软件，或改变信任边界、权限、身份、数据处理、外部接口、依赖或部署暴露面 | [`engineering/security.md`](engineering/security.md) |

适用多个情形时读取对应子规范。安全要求按项目威胁和数据风险选择；纯文本或不接触相关边界的局部变更无需执行全部安全检查。
