## Domain Contracts (Tools fixed, DB to be re-built)

### Retail
- **Policies (must keep)**
  - 必须身份认证（email 或 name+zip），即使用户提供 user_id。
  - 写库前列出动作细节并获得明确 yes；一次只调用一个 tool，tool 调用与回复分步。
  - 只能服务同一用户；超范围转人工需调用 transfer_to_human_agents 后固定话术。
- **Tools (保持与 benchmark 一致)**
  - find_user_id_by_email, find_user_id_by_name_zip
  - get_user_details, get_order_details, get_product_details, list_all_product_types
  - modify_user_address
  - cancel_pending_order
  - modify_pending_order_address, modify_pending_order_payment, modify_pending_order_items
  - return_delivered_order_items, exchange_delivered_order_items
  - calculate, think, transfer_to_human_agents
- **DB Schema（重构但字段一致）**
  - users: user_id, email, default_address, payment_methods[{id, source, ...}], orders[list]
  - products: product_id, name, variants[{item_id, options, available, price}]
  - orders: order_id, user_id, address, items[{item_id, product_id, price, options}], fulfillments, status(pending/processed/delivered/cancelled), payment_history[{transaction_type, amount, payment_method_id}]

### Airline (Travel)
- **Policies**
  - 写库前列出动作细节并要 yes；单次一个 tool；tool 调用与回复分步。
  - 转人工：先调用 transfer_to_human_agents，再固定话术。
  - cabin/会员/舱等约束、basic economy 不可改、取消规则等按 policy.md。
- **Tools (保持一致)**
  - search_direct_flight, search_onestop_flight, list_all_airports
  - get_user_details, get_reservation_details
  - book_reservation, cancel_reservation
  - update_reservation_flights, update_reservation_passengers, update_reservation_baggages
  - send_certificate, calculate, think, transfer_to_human_agents
- **DB Schema（重构但字段一致）**
  - users: user_id, email, addresses, dob, payment_methods, membership_level, reservation_numbers
  - flights: flight_number, origin, destination, dates[{status, availability, prices, actual times}]
  - reservations: reservation_id, user_id, trip_type, flights, passengers, payment_methods, created_time, baggages, insurance_info

### TaskSpec (统一契约)
```python
id: str
description: {purpose?, relevant_policies?, notes?}
user_scenario: {
  persona?,
  instructions: {
    task_instructions,
    domain,
    reason_for_call,
    known_info,
    unknown_info?
  }
}
initial_state?: any
evaluation_criteria: {
  actions: [{action_id, name, arguments, info?}],
  communicate_info: [str],
  nl_assertions?: [str]
}
annotations?: any
```

**原则**：工具/参数/策略保持与 benchmark 一致；DB 内容全新重构；任务指令不复用官方文本但保持类似业务逻辑。
