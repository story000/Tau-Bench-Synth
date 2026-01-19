## Templates & Generation Guidelines (No API Usage)

### Retail Templates
- **认证前置**：第一步工具必须 `find_user_id_by_email` 或 `find_user_id_by_name_zip`。
- **动作链模式**：
  - Pending 取消：认证 → get_order_details(status=pending) → 列取消明细+要 yes → cancel_pending_order
  - Pending 修改地址/付款/商品：认证 → get_order_details(status=pending) → 列修改明细+要 yes → modify_pending_order_address/payment/items
  - Delivered 退货：认证 → get_order_details(status=delivered) → 列退货明细+要 yes → return_delivered_order_items
  - Delivered 换货：认证 → get_order_details(status=delivered) → get_product_details(新项) → 列换货明细+要 yes → exchange_delivered_order_items
  - 用户默认地址修改：认证 → get_user_details → 列修改细节+要 yes → modify_user_address
  - 纯信息查询：认证 → get_user_details / list_all_product_types / get_product_details (无写库)
- **复杂扩展（可选）**：批量修改多个 pending 订单；跨订单对比选品；退款途径限制提示。

### Airline Templates
- **信息类**：认证 → get_reservation_details / get_user_details → 计算并 communicate_info（行李额度、会员等级校验、航班状态/延误/赔偿资格、座位/航段信息）。不写库。
- **写库类**：认证 → get_reservation_details → 列明细+要 yes → 写库工具：
  - 取消：cancel_reservation（遵守 basic economy/起飞状态/保险/24h 等规则）
  - 改签：update_reservation_flights（保持 O/D，检查 basic economy 不改）
  - 改舱/加行李：update_reservation_baggages / update_reservation_flights（舱位一致、已飞段不可改）
  - 赔偿/代金券：send_certificate（需确认延误/取消事实和会员/保险/舱位资格，不主动 unless user 要）
- **异态覆盖**：航班延误/取消、会员等级差异、舱位差异（行李额度/改签规则）。

### Text Generation & Dedup
- 改写 `task_instructions/reason_for_call/known_info/unknown_info`，不复用官方文本；可用模板+同义改写。
- 去重：对 (action_name + sorted args) 做哈希；文本层用 embedding 相似度聚类过滤（阈值自定）；必要时重采样 DB 实体。
- 多样性：调整生成温度；预置多 persona/语气模板；随机插入/省略非关键细节，但保持信息充分。

### Quality & Validation (离线设计)
- 重放标注 actions 计算 DB hash，与标注比较；检查状态合规（订单状态、航班/舱位约束）。
- 规则检查：认证先行、写库需确认、单 tool 调用、转人工流程正确。
- 生成解释日志：记录为何动作合法/不合法（便于调试）。

### Export & Partition
- 导出 `tasks.json`（TaskSpec 列表）与轨迹文件（messages/tool_calls/tool_outputs/costs）。
- 分片：按域/难度/失败率/动作类型分 train/dev/test；可标注 easy/medium/hard。
- 记录元数据：生成脚本版本、种子、时间戳、参数。
