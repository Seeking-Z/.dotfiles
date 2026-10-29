# 规范依据与维护说明

本文件供核查来源，不增加正文未规定的义务。历史资料保留原记录的版本，本次精简未重新核验其全部内容；采用具体技术结论时仍须核实当前适用版本。

## 保留的个人偏好

| 原有要求 | 当前归属 |
| --- | --- |
| 持续拆分到最小有意义职责，允许一文件一类，并保留停止条件 | [个人规范](../AGENTS.md)的实现与操作 |
| 最小化实现、实验及影响，先通过最小有效检查再覆盖必要验收 | [个人规范](../AGENTS.md)的实现与验证 |
| 新项目逐项核对实质细节，确认或明确委托后实施，并存档供后续 agents 恢复 | [需求与项目记录](requirements.md) |
| 根据事实采用合理工程做法，避免无依据的复杂结构 | [工程专题](engineering.md) |

## 2026-10-29 精简决定

用户要求判断规范是否过多，随后明确授权直接按最佳判断修改。此次将通用规则集中，缩窄专题触发，保留上述个人偏好。

| 原内容 | 处理及理由 |
| --- | --- |
| workflow、principles、execution、testing | 常用决策、操作边界和验证标准并入个人入口；移除重复声明、通用测试分类及方法示例，不再强制单独全文读取。 |
| requirements 及 discovery、project-records | 合并为需求与项目记录；保留确认门槛、14 个核对维度及恢复依据，长模板改为必要字段。 |
| engineering 及 design、implementation、security、user-experience | 合并为工程专题；常用原则上移入口，保留契约、状态、安全和交互的具体约束，移除重复实现指导。 |
| delivery | 普通差异审查上移入口；保留构建、发布、迁移和运维要求，仅相关任务读取。 |
| module-maintenance 及 modules、rules | 合并为规范维护；以唯一正文、语义迁移和引用验证代替两套近似操作清单。 |

这是对阅读方式和规则详略的调整，不声称逐句等价。常用要求由多份全文改为单一入口，专题按实际任务触发；不把删去的工程教材条目视为允许忽略项目质量要求。后续只针对真实、反复出现的问题补规则，避免重新堆积全文必读链。

## 任务版本控制决定

用户明确要求任务开始前保存版本，结束后自动本地提交且不 push。规则放在[个人规范](../AGENTS.md)的“版本控制”中，作为修改任务的默认生命周期；目前无需额外技能、脚本或自动 hooks。以后若出现复杂且重复的提交整理流程，可将操作方法提取为技能，入口仍保留触发与授权规则。

干净仓库复用当前提交；已有未提交内容先经审查建立独立检查点，再提交任务结果。只读、无变化任务不制造空提交。检查点会将既有可版本化改动写入本地历史，其含义是可恢复的起点，不是质量验收；无关并发改动不混入任务结果，敏感和未保存内容须明确处理。

## 本次核查的官方资料

- [AGENTS.md 加载规则](https://learn.chatgpt.com/docs/agent-configuration/agents-md)：区分全局指令和沿项目路径发现的指令；普通模块链接不是自动递归加载机制。本地模块阅读量由入口要求决定，不能把全部 Markdown 字节相加当作启动注入量。
- [Codex 最佳实践](https://learn.chatgpt.com/guides/best-practices)：全局保存个人默认，项目保存具体约定；主文件简短、准确，详细流程按任务引用。此次合并数量是针对现有内容的判断，不是官方文件数量或行数限制。
- [Codex 自定义机制](https://learn.chatgpt.com/docs/customization/overview)：`AGENTS.md` 承载持续生效的指导，技能承载按需选择的可复用流程；单独创建技能不等于注册了自动执行的任务开始或结束钩子。此次把简短的自动本地提交规则直接放入入口。

## 历史工程参考

| 来源与原记录版本 | 保留的设计理由 |
| --- | --- |
| [NASA Systems Engineering Handbook，Appendix C–E](https://www.nasa.gov/reference/system-engineering-handbook-appendix/)（在线版） | 需求可验证，并能追溯到验收依据；不引入整套航天流程。 |
| [Google：Small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html)（在线版） | 小而自包含的变更，不用行数代替职责判断。 |
| [Google：Code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html)（在线版） | 核对设计、正确性、复杂度、测试与文档。 |
| [Google：Test Sizes](https://testing.googleblog.com/2010/12/test-sizes.html)（2010-12） | 按验证范围和资源依赖分层，不套固定时间阈值。 |
| [Michael Nygard：Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)（2011-11-15） | 保存重要决定的背景、取舍、状态与替代关系。 |
| [NIST SSDF 1.1](https://csrc.nist.gov/pubs/sp/800/218/final)（2022-02） | 按风险处理开发、发布和漏洞根因。 |
| [OWASP ASVS 5.0.0](https://asvs.owasp.org/)（2025-05-30） | 按实际攻击面选择可验证控制，不声称覆盖或认证。 |
| [W3C 可访问性原则](https://www.w3.org/WAI/fundamentals/accessibility-principles/)及 [ARIA APG](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/)（在线版） | 验证实际语义与交互，不以 ARIA 标记代替行为。 |

文本及场景审查只能证明规范表达和导航可用；未来会话的遵循效果仍需在实际任务中观察。
