# Telecom 合成数据设计稿

## DB 输出格式（对齐 domains/telecom）
- `plans`: `plan_id`, `name`, `data_limit_gb`, `price_per_month`, `data_refueling_price_per_gb`。
- `devices`: `device_id`, `device_type`, `model`, `imei`, `is_esim_capable`, `activated`, `activation_date`, 可选 `last_esim_transfer_date`。
- `lines`: `line_id`, `phone_number`, `status`(Active/Suspended/Pending Activation/Closed)，`plan_id`, `device_id`，`data_used_gb`, `data_refueling_gb`, `roaming_enabled`, `contract_end_date`, `last_plan_change_date`，可选 `last_sim_replacement_date`、`suspension_start_date`。
- `customers`: `customer_id`, `full_name`, `date_of_birth`, `email`, `phone_number`, `account_status`, `created_at`, `last_extension_date`, `goodwill_credit_used_this_year`，嵌套 `payment_methods`（`method_type/account_number_last_4/expiration_date`），`address`（street/city/state/zip_code），关联 `line_ids`、`bill_ids`。
- `bills`: `bill_id`, `customer_id`, `period_start/period_end/issue_date/due_date`, `total_due`, `status`(Draft/Issued/Paid/Overdue/Awaiting Payment/Disputed)，`line_items`（`description/amount/date/item_type`）。
- `device_state`（对应 user_db）：`device` 顶层含 `sim_card_status/sim_card_missing/airplane_mode/network_signal_strength/network_technology_connected/network_connection_status/battery_level/data_enabled/roaming_enabled/network_mode_preference/wifi_enabled/wifi_connected/wifi_signal_strength/wifi_calling_enabled/wifi_calling_mms_over_wifi/data_saver_mode/vpn_enabled_setting/vpn_connected` 等；`active_apn_settings`、`app_statuses.<app>.permissions`。

## 任务模板覆盖面
- 漫游/出国：用户 abroad + user 侧 roaming off、线路未开启漫游 → `toggle_roaming`(user) + `enable_roaming`(assistant) + 速度断言。
- 无服务/飞行模式/SIM 缺失：初始化 `airplane_mode=true` 或 `sim_card_missing=true`，动作 `toggle_airplane_mode`/`reseat_sim_card`/`reset_apn_settings` + `reboot_device`。
- 流量超限：线路 `data_used_gb > data_limit_gb`，动作 `refuel_data` 或 plan 切换（可预留），失败路径转人工。
- 数据慢：`network_mode_preference=2g/3g`、`data_saver_mode=true` 或 `vpn_connected=true`，动作 `set_network_mode_preference`/`toggle_data_saver_mode`/`disconnect_vpn`，必要时 `reset_apn_settings+reboot_device`，断言 speed_test 达到 excellent。
- MMS 失败：APN MMSC 缺失 + 消息权限缺失，动作 `reset_apn_settings` + `grant_app_permission(storage/sms)` + `reboot_device`。
- 账单逾期/停机：bill=Overdue + line Suspended，动作 `send_payment_request` → `make_payment`（仅 ticket 授权时）→ `resume_line`，断言 bill=Paid、line=Active。
- 合同到期停机 / SIM 锁：初始化 contract_end_date 过期或 `sim_card_status=locked`，动作 `transfer_to_human_agents`。

## 初始化与断言自洽
- `initial_state.initialization_actions` 同时操作 user 侧（设备状态，如漫游关、airplane_mode 开、数据禁用、APN 缺失）和 assistant 侧（线路状态、bill 状态）。
- `evaluation_criteria.actions` 按 policy 单调用顺序；`env_assertions` 检查设备状态（如 `assert_mobile_data_status=true`、`assert_internet_speed=excellent`）或 carrier 状态（bill status、line status）。
- 每模板生成后本地校验：用初始化状态跑动作序列模拟，确认断言可满足；若 ticket 无支付授权则禁止 `make_payment`。

## 质量与多样性控制
- 去重策略：动作链哈希 + 关键槽位(phone_number/line_id/plan_id/bill_id) 组合去重；同一线/账单在同一批任务中使用次数限制（后续生成器中按集合跟踪）。
- LLM 提示：锁定 ID/姓名/号码/金额；失败即停；温度 0.7，可按需降低；`max_prompts`=任务数以保证全面改写。
- 覆盖监控：记录模板分布与线状态(Active/Suspended)覆盖，统计漫游/超限/慢速/MMS/账单/转人工占比；校验脚本通过率 + 断言字段完整度。
