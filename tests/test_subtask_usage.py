from unittest.mock import Mock

from benchmark.evaluator import Evaluator


def test_subtask_usage_includes_each_stream_once():
    evaluator = Evaluator.__new__(Evaluator)
    evaluator.run_subtasks = True
    evaluator.answer_to_metric_dict = {"exact": ["success"]}
    evaluator.evaluate_response_with_metric = Mock(return_value=(1.0, 5, 3, 2))

    def task(name):
        return {"id": name, "answer_type": "exact", "answer": 1}

    def response(name):
        return {"task_id": name, "model_output": {"answer": 1}}

    parent = dict(task("parent"), subtasks=[task("a"), task("b")])
    first = dict(response("a"), token_usage_sut=10, token_usage_sut_input=6, token_usage_sut_output=4)
    second = response("b")  # Cached response without usage fields.
    result, *_ = evaluator._evaluate_result_for_task(
        dict(response("parent"), subresponses=[first, second]), parent, evaluate_pipeline=False
    )

    # Two five-token metric calls plus one ten-token system response.
    assert result["token_usage_subtask_eval"] == 20
    assert result["token_usage_subtask_eval_input"] == 12
    assert result["token_usage_subtask_eval_output"] == 8
    assert result["token_usage_metrics"] == 5
