# τ² Bench 合成数据计划

- [x] 现状盘点
  - [x] 梳理 retail/airline 现有生成脚本接口与输出结构（DB、tasks、LLM 改写约束）。
  - [x] 对照 `domains/telecom`（policy/workflow/db.toml/user_db.toml/tasks_small.json）提取工具/状态字段与任务 schema 差异。
  - [x] 确认当前 repo 是否已有 telecom env（如缺失则记录引入 τ²-bench env 代码的需求/路径）。

- [x] 数据合成设计
  - [x] 定义 telecom DB 输出格式（plans/devices/lines/customers/bills + device_state），命名/字段与 policy 保持一致。
  - [x] 设计 telecom 任务模板覆盖面：漫游未开、无服务/飞行模式/SIM 缺失、流量超限/补流量、慢速/VPN/APN、MMS 权限缺失、账单逾期停机、合同到期需转人工。
  - [x] 指定初始状态与断言映射：初始化动作（user/assistant）→ 预期 env_assertions / reward_basis，自洽性检查规则。

- [x] 脚本落地（保持接口风格一致）
  - [x] 扩展 `generate_synthetic_db.py` 或新增 `generate_synthetic_db_telecom.py`：`--domain telecom`，参数 `--num-customers/lines/devices/bills --seed`，输出 JSON/TOML。
  - [x] 新增 `generate_synthetic_tasks_telecom.py`：参数与 LLM 版任务脚本一致（`--num-tasks --seed --apply-llm --model --max-prompts`），支持 slot-lock 改写 `task_instructions/reason/ticket`。
  - [x] 扩展 `pipeline_generate_all.py` 增加 telecom 分支：串联 DB→任务→强制 LLM，输出目录结构与其他域一致。

- [x] 校验与重放
  - [x] 编写结构/合法性校验脚本：校验字段、动作参数合法性、初始化与断言自洽性（可离线，不依赖 LLM）。
  - [x] 若引入 telecom env：复用/适配 `eval_synthetic.py` 支持 `--domain telecom`，跑少量任务验证成功率/奖励。（当前 repo 无 telecom env，待引入后再实际跑评估）

- [x] 质量与多样性控制
  - [x] 去重策略：动作哈希 + 关键槽位（phone_number/line_id/plan_id）去重，随机种子可复现。
  - [x] LLM 提示词：锁槽位、失败即停，必要时降温/重试；占位符命名（如 `TEL_REASON_*`）确保安全替换。
  - [x] 覆盖/分布监控：统计各模板占比、状态覆盖（Active/Suspended/roaming 等），抽样检查文本多样性。

- [x] 文档与交付
  - [x] 在 README/pipeline.md 增补 telecom 生成与评估示例命令。
  - [x] 给出最小运行示例（生成 3~5 条任务 + 校验/评估命令），记录依赖与环境变量需求。
