from twin.digital_twin import Hypothesis, run


def test_healthy_flight_raises_no_alarm():
    assert run(Hypothesis(), seconds=30)[0] is None


def test_engine_failure_is_detected_and_identified():
    alarm, ranked = run(Hypothesis("engine_fail_1", 10.0), seconds=25)
    assert 10.0 < alarm[0] < 16.0
    assert ranked[0][1].fault == "engine_fail_1"
