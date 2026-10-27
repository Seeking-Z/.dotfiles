# 工程规范的参考依据

本文件保存制定规范时实际查阅的一手资料及采用理由，供复查和后续维护。具体义务以本地规范正文为准；外部资料的全部流程、工具或组织要求不自动成为个人要求。在线内容和工具行为可能变化，项目采用时核实适用版本。

## 用户要求与实现方式

| 要求 | 本规范中的落实 |
| --- | --- |
| 持续划分到不能再划分，允许一文件一类 | [`基本原则`](principles.md) 定义最小有意义职责及停止条件；[`实现规范`](engineering/implementation.md) 默认独立公开类或组件独立文件，并说明内聚性和语言约束下的例外。 |
| 最小化，测试先通过最小测试 | [`基本原则`](principles.md) 限定范围、实现、资源和实验；[`测试规范`](testing.md) 从最小有效验证扩展到必要的完整验收范围。 |
| 新项目逐项与用户校对细节，并存档给后续 agents | [`需求入口`](requirements.md) 规定核对与实施门槛，[`需求核对`](requirements/discovery.md) 覆盖适用细节，[`项目记录`](requirements/project-records.md) 保存需求、确认、决定、验收与接续状态。 |
| 查证并纳入合理的工程做法 | 以下资料用于形成可验证、可维护的默认做法；本地规范中的具体取舍由本次任务授权，后续项目仍按其范围与约束裁剪。 |

## 已查阅资料

| 来源与版本 | 支持的判断 | 对应模块 |
| --- | --- | --- |
| [NASA Systems Engineering Handbook，Appendix C–E](https://www.nasa.gov/reference/system-engineering-handbook-appendix/)（在线版） | 需求应明确、可验证、有可追溯依据；记录未决项和假设，并把需求连接到验证证据。借鉴需求质量标准，不引入航天项目的整套组织流程。 | 需求与项目记录 |
| [Google Engineering Practices：Small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html)（在线维护版） | 变更应小且自包含，保留理解和验证所需的上下文；以完整职责判断大小，不套用行数阈值。 | 基本原则、工作流、交付 |
| [Google Engineering Practices：What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html)（在线维护版） | 从设计、复杂度、正确性、测试和文档审查改动；避免为假想需求泛化，测试应能检出错误。 | 工程、测试与交付 |
| [Google Testing Blog：Test Sizes](https://testing.googleblog.com/2010/12/test-sizes.html)（2010 年 12 月） | 测试范围、隔离与资源依赖应明确，不同规模承担不同验证责任。采用分层和隔离思路，不采用文章中的旧运行时实现或固定时间阈值。 | 测试 |
| [Michael Nygard：Documenting Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)（2011-11-15） | 用简短、可持续更新的记录保存重要选择的背景、决定、状态和后果，保留替代关系。 | 项目记录与设计 |
| [NIST SP 800-218：SSDF 1.1](https://csrc.nist.gov/pubs/sp/800/218/final)（2022 年 2 月） | 将安全纳入开发生命周期，关注软件保护、发布和漏洞根因反馈；采用与项目风险相称的实践。 | 安全与交付 |
| [OWASP ASVS 5.0.0](https://asvs.owasp.org/)（2025-05-30） | Web 应用安全要求可以作为具体、可验证的控制项。按实际攻击面选取，不声称遵循本规范便取得认证或覆盖全部安全风险。 | 需求、安全与测试 |
| [W3C WAI：Accessibility Principles](https://www.w3.org/WAI/fundamentals/accessibility-principles/) 与 [ARIA APG：Read Me First](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/)（在线版） | 交互需可感知、可操作并表达正确语义；ARIA 声明本身不会提供完整交互。按目标平台验证实际可访问性。 | 用户交互与测试 |

## 后续查证

- 对会影响实现的事实优先查项目材料、适用版本的官方文档或最小实验。记录结论和适用条件，区分来源陈述与本地设计取舍。
- 引入或修订参考依据时，更新具体受影响的规则和来源，避免只增加链接而不解决实际问题。来源失效或相互冲突时核实证据，不能据链接存在就认为规则正确。
- 文档和场景审查验证的是规范文本的可执行性；未来 agent 是否实际遵循仍需结合真实项目观察，再对有证据的问题修正。
