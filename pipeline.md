- **目标**：生成与 benchmark 工具/策略对齐的全新合成数据（DB 重建 + 任务生成 + LLM 文本改写），确保工具名/参数/schema 保持一致，任务文本和实体与原测试集不同；并提供离线评估脚本在合成数据上跑基准，查看成功率/奖励。

## 核心脚本
- `scripts/pipeline_generate_all.py`：一键生成新 DB + 合成任务，强制 LLM 改写，失败即报错退出。
- `scripts/generate_synthetic_db.py`：按 benchmark schema 重建 DB（retail/airline/telecom）。
- `scripts/generate_synthetic_tasks_llm.py`：基于新 DB 生成 tasks.json（retail/airline，兼容 benchmark），支持 LLM 改写文本。
- `scripts/generate_synthetic_tasks_telecom.py`：生成 telecom 任务（tau2 schema），支持 LLM 改写。
- `scripts/prepare_tau2_telecom_data.py`：把合成 telecom 数据整理成 tau2 CLI 可直接消费的目录。
- `scripts/eval_synthetic.py`：在合成数据上跑 tau-bench agent/user（retail/airline），输出成功率/奖励。

## 环境要求
- Python 3.13（或 3.10+）。
- openai>=1.0；环境变量必须有 `OPENAI_API_KEY`，如用自定义网关可设 `OPENAI_BASE_URL`。
- 可联网调用 LLM（生成阶段和评估阶段都需联网；缺 key/调用失败会抛错，不会静默跳过）。

## 数据合成逻辑（简述）
- **工具契约**：完全沿用 benchmark 工具名/参数/schema；动作序列遵守 policy（认证→读→确认→写；单次 tool 调用）。
- **DB 重建**：
  - retail：随机生成 users/products/orders（含 delivered/pending 状态、支付方式、地址），字段与原 schema 对齐。
  - airline：随机生成 users/flights/reservations（含航段、舱位、会员等级、行李额度、可改签/可取消规则），字段与原 schema 对齐。
  - telecom：随机生成 plans/devices/lines/customers/bills + device_state（roaming/airplane/APN/VPN/权限等），字段与 tau2 telecom schema 对齐。
- **任务生成**：基于新 DB 采样实体，模板化生成骨架任务：
  - retail：退已送达、改 pending（地址/商品）、换货等。
  - airline：行李额度问询、取消/改签/加行李等。
  - telecom：漫游未开、流量超限补流量、慢速/VPN/网络模式/Data Saver、MMS/APN 重置、账单逾期停机、SIM 锁转人工等，含 env_assertions。
  - 每条任务写出 evaluation_criteria.actions（工具链）+ communicate_info/nl_assertions/env_assertions，保证评测可比对。
- **LLM 改写**：默认对 `task_instructions` 做多样化改写（槽位保护）；若 LLM 报错/未配置 key 会直接抛错终止。

## 一键生成示例
Retail：
```bash
cd /Users/liusiyuan/Desktop/AIVC/data/tau2
set -a && source .env && set +a
python scripts/pipeline_generate_all.py \
  --domain retail \
  --out-root synthetic_retail_full \
  --num-users 50 --num-products 30 --num-orders 100 \
  --num-tasks 50 --seed 42 \
  --llm-model gpt-5.2
```

Airline：
```bash
cd /Users/liusiyuan/Desktop/AIVC/data/tau2
set -a && source .env && set +a
python scripts/pipeline_generate_all.py \
  --domain airline \
  --out-root synthetic_airline_full \
  --num-users 50 --num-flights 20 --num-reservations 100 \
  --num-tasks 50 --seed 42 \
  --llm-model gpt-5.2
```

Telecom：
```bash
cd /Users/liusiyuan/Desktop/AIVC/data/tau2
set -a && source .env && set +a
python scripts/pipeline_generate_all.py \
  --domain telecom \
  --out-root synthetic_telecom_full \
  --num-customers 20 --num-lines 40 --num-devices 40 --num-bills 40 \
  --num-tasks 20 --seed 42 \
  --llm-model gpt-5.2
```

输出目录结构：
- DB：`<out-root>/db/` 下的 users.json / products.json / orders.json（retail）或 users.json / flights.json / reservations.json（airline）。
- Telecom：`<out-root>/db/` 下的 plans.json / devices.json / lines.json / customers.json / bills.json / device_state.json。
- 任务：`<out-root>/tasks.json`（TaskSpec 兼容 benchmark，动作链遵守 policy，task_instructions 经 LLM 改写且槽位正确）。

最小校验（telecom 结构合法性）：
```bash
python scripts/validate_telecom_synthetic.py \
  --db-dir synthetic_telecom_full/db \
  --tasks synthetic_telecom_full/tasks.json
```
若需评估 telecom：运行 `scripts-tau2/prepare_tau2_telecom_data.py` 生成 tau2 数据目录（含 policy/user_db/split），设置 `TAU2_DATA_DIR`，用 tau2 CLI 评估：
```bash
TAU2_DATA_DIR=/Users/liusiyuan/Desktop/AIVC/data/tau2/synthetic_telecom_full/tau2_data \
/Users/liusiyuan/opt/anaconda3/envs/llms/bin/python -m tau2.cli run \
  --domain telecom \
  --agent-llm gpt-5.2 --user-llm gpt-5.2 \
  --num-trials 1 --num-tasks 2 \
  --task-set-name telecom \
  --task-split-name base
```

## 参数细节
- `--seed`：控制随机性，可复现。
- `--num-*`：控制 DB/任务规模（按域不同：products/orders 或 flights/reservations）。
- `--llm-model`：默认 gpt-5.2，可改；若无可用模型会抛错退出。
- 无 `--no-llm` 选项（pipeline 强制 LLM）；若要仅生成骨架可直接调 `scripts/generate_synthetic_tasks_llm.py --apply-llm` 改为 `--apply-llm`/`--no-llm` 自行实验。

## 评估合成数据（对齐 tau-bench 逻辑）
示例：
```bash
cd /Users/liusiyuan/Desktop/AIVC/data/tau2
set -a && source .env && set +a
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 scripts/eval_synthetic.py \
  --domain retail \
  --db-dir synthetic_retail_full/db \
  --tasks synthetic_retail_full/tasks.json \
  --model gpt-5.2 --model-provider openai \
  --user-model gpt-5.2 --user-model-provider openai \
  --user-strategy llm \
  --max-concurrency 1 \
  --start-index 0 --end-index 2 \
  --verbose-full --include-task \
  --out results/eval_synth_retail_0_2.json
```

说明：
- `--start-index/--end-index` 采用左闭右开切片；`--end-index 2` 会跑 task[0], task[1]。
- `--verbose`：终端打印每个任务的状态（紧凑）。
- `--verbose-full`：终端打印每个任务的完整 info（类似原 benchmark 的详细 JSON）。
- `--include-task`：将原始 task spec 写入结果 JSON，便于对齐排查。
- `--out`：保存 EnvRunResult list（含 reward、actions、agent_total_cost 等）；不传则仅打印。

典型输出：终端显示总任务数/成功数/平均奖励；若 `--out` 设定，结果文件会包含每个任务的运行详情，可与原 tau-bench 输出对照。

## 质量/多样性保障
- 工具契约锁定：动作名/参数完全复用 benchmark，避免漂移。
- DB/任务去重：随机采样 + 约束，不复用原测试集文本/实体；LLM 改写带来文本多样性。
- 失败即停：LLM/网络问题直接抛错，防止静默未改写。

## 扩展/自定义
- 想增加模板：编辑 `scripts/generate_synthetic_tasks_llm.py`，新增模板函数，保持 policy 约束。
- 想改 LLM 参数：传 `--llm-model`；如需改温度，可在脚本内调整 `TEMPERATURE` 常量。
- 想仅做 DB 生成：单独运行 `scripts/generate_synthetic_db.py`，再用任务脚本消费。
