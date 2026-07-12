from app.services.query_planner import plan_query


def test_plan_query_routes_watch_time_to_statistics():
    plan = plan_query("How many hours have I spent watching AI agents?")

    assert plan.mode == "statistics"
    assert plan.statistic_kind == "watch_time"
    assert plan.search_query == "ai agents"


def test_plan_query_routes_creator_without_subject_to_top_creators():
    plan = plan_query("Which creator have I watched most?")

    assert plan.mode == "statistics"
    assert plan.statistic_kind == "top_creators"
    assert plan.search_query == ""


def test_plan_query_routes_recommendations():
    plan = plan_query("Recommend something related to venture capital")

    assert plan.mode == "recommendation"
    assert plan.search_query == "venture capital"
