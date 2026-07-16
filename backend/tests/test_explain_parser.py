from app.infrastructure.parsers.explain_parser import parse_explain_json


def test_parse_explain_json_minimal_plan() -> None:
    raw_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Startup Cost": 0.0,
                "Total Cost": 10.0,
                "Plan Rows": 5,
                "Plan Width": 24,
                "Actual Rows": 5,
                "Actual Loops": 1,
                "Relation Name": "users",
                "Alias": "u",
                "Filter": "id > 10",
                "Shared Hit Blocks": 10,
                "Shared Read Blocks": 0,
                "WAL Records": 2,
                "WAL Bytes": 128,
                "Plans": [],
            },
            "Planning Time": 0.2,
            "Execution Time": 1.4,
            "Settings": {"work_mem": "4096kB"},
        }
    ]

    plan = parse_explain_json(raw_json)

    assert plan.root_operator.operator_type == "Seq Scan"
    assert plan.root_operator.relation_name == "users"
    assert plan.root_operator.estimated_width == 24
    assert plan.planning_time_ms == 0.2
    assert plan.execution_time_ms == 1.4
    assert plan.buffer_statistics is not None
    assert plan.buffer_statistics.shared_hit == 10
    assert plan.wal_records == 2
    assert plan.wal_bytes == 128
    assert plan.planning_settings == {"work_mem": "4096kB"}
    assert plan.raw_json["explain"] == raw_json
