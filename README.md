---
license: mit
task_categories:
- text-generation
language:
- en
pretty_name: Tau^2 Bench Data
---
# Dataset Summary

Tau^2 Bench 扩展了原 Tau Bench，提供 retail / airline / telecom 三个域的工具、策略和任务数据，用于多轮对话任务求解评测。核心生成/运行流程：

- 一键生成：`scripts/pipeline_generate_all.py` 重建 DB 并生成合成任务（强制 LLM 改写）。支持域：
  - retail：`--num-users --num-products --num-orders`
  - airline：`--num-users --num-flights --num-reservations`
  - telecom：`--num-customers --num-lines --num-devices --num-bills`
- 任务生成：retail/airline 使用 `scripts/generate_synthetic_tasks_llm.py`；telecom 使用 `scripts/generate_synthetic_tasks_telecom.py`（漫游、流量超限、慢速/VPN、MMS/APN、逾期停机、SIM 锁等模板）。
- LLM 改写：默认对 `task_instructions` 改写，槽位保护；缺 `OPENAI_API_KEY` 会中止。
- 评估：
  - retail/airline：`scripts/eval_synthetic.py` 复用 tau-bench agent/user。
  - telecom（含轨迹生成）：三步走——
    1) 生成任务（需 `OPENAI_API_KEY`）：  
       ```bash
       export OPENAI_API_KEY=...   # 如有 OPENAI_BASE_URL 也设上
       python scripts/pipeline_generate_all.py \
         --domain telecom \
         --out-root synthetic_telecom_full \
         --num-customers 20 --num-lines 40 --num-devices 40 --num-bills 40 \
         --num-tasks 20 --seed 42 \
         --llm-model gpt-5.2
       ```
    2) 准备 tau2 数据目录（含 db.json/db.toml/tasks.json 与 simulation_guidelines 占位）：  
       ```bash
       python scripts-tau2/prepare_tau2_telecom_data.py \
         --synthetic-root synthetic_telecom_full \
         --out-dir synthetic_telecom_full/tau2_data
       ```
    3) 设置 `TAU2_DATA_DIR` 运行 tau2 CLI（产出 traj），将路径替换为你的本地位置：  
       ```bash
       export TAU2_DATA_DIR="/path/to/synthetic_telecom_full/tau2_data"
       python -m tau2.cli run \
       --domain telecom \
       --agent-llm gpt-5.2 --user-llm gpt-5.2 \
       --num-trials 1 --num-tasks 2 \
       --task-set-name telecom --task-split-name base \
        --log-level DEBUG
       ```

最小示例命令：
```bash
# retail
python scripts/pipeline_generate_all.py --domain retail --out-root synthetic_retail_full \
  --num-users 50 --num-products 30 --num-orders 100 --num-tasks 50 --seed 42 --llm-model gpt-5.2
# airline
python scripts/pipeline_generate_all.py --domain airline --out-root synthetic_airline_full \
  --num-users 50 --num-flights 20 --num-reservations 100 --num-tasks 50 --seed 42 --llm-model gpt-5.2
# telecom
python scripts/pipeline_generate_all.py --domain telecom --out-root synthetic_telecom_full \
  --num-customers 20 --num-lines 40 --num-devices 40 --num-bills 40 --num-tasks 20 --seed 42 --llm-model gpt-5.2
```

如需直接获取原始数据，可使用：
```python
hf download HuggingFaceH4/tau2-bench-data --repo-type dataset --local-dir data/tau2
```
