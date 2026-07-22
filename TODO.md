# Error Fixing TODO

## ✅ Step 1: Fix `src/agents/base.py`
- [x] Fix indentation error (line 50: `       self.llm` → `        self.llm`)
- [x] Add missing `self.name = name` assignment

## ✅ Step 2: Fix `src/data/models.py`
- [x] Add `raw_data` field to `AgentResult` dataclass

## ✅ Step 3: Fix `src/storage/sql/database.py`
- [x] Remove unreachable `return counts` dead code in `insert_orders`
- [x] Fix `is_returned` type mismatch (string to bool)

## ✅ Step 4: Fix `src/agents/risk_agent.py`
- [x] Fix `gather_inventory_data_node` SQL query (split into aggregate + detail queries)
- [x] Fix `critical_products` reference (now uses `critical_products` variable)

## ✅ Step 5: Fix `pyproject.toml` & `requirements.txt`
- [x] Add `pydantic-settings` dependency

## 🎉 All 10 errors fixed!

