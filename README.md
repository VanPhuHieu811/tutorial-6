# Minh chứng Activity 3 – Sinh mã nguồn từ đặc tả

Thư mục này đi kèm chương 10 của báo cáo.

| File | Nội dung |
|---|---|
| `spec_assign_job.md` | Đặc tả tính năng giao việc, chép nguyên văn vào dự án trước khi gọi agent |
| `src/api`, `src/domain`, `src/repository`, `src/service` | Mã do Claude Code (Opus 5.5) sinh ra ngày 10/12/2026, giữ nguyên, chưa chỉnh sửa |
| `src/field_repair_tracker/` | Thư mục mẫu do `uv init` tạo, không phải do agent tạo |
| `tests/test_assign_job.py` | 13 test do nhóm bổ sung (repository trong bộ nhớ, thông báo giả, middleware giả lập JWT) |
| `pyproject.toml` | Cấu hình của `uv init`; nhóm chỉ thêm hai mục `[tool.pytest.ini_options]` (pythonpath = ["src"]) và `[tool.coverage.run]` |
| `claude_code_export_2026-12-10.txt` | File export hội thoại của phiên Claude Code |

## Chạy lại kiểm tra (cần cài uv)

```
uv sync
uv run ruff check src
uv run ruff format --check src
uv run mypy --strict src
uv run pytest --cov=src --cov-branch
```
