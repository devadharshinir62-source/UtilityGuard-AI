import pytest

from backend.safety import detect_hazard


@pytest.mark.parametrize(
    "message",
    [
        "There is smoke coming from the compressor.",
        "The motor is burning.",
        "I can see sparks from the unit.",
        "I got an electric shock while touching it.",
        "There is a gas leak near the equipment.",
        "The machine has a strange chemical smell.",
        "Oil is spraying from the equipment.",
        "The receiver tank looks damaged.",
        "The breaker keeps tripping repeatedly.",
    ],
)
def test_dangerous_messages_detect_hazard(message):
    is_hazard, reason = detect_hazard(message)

    assert is_hazard is True
    assert reason != ""


@pytest.mark.parametrize(
    "message",
    [
        "The compressor is not starting.",
        "The VRV unit is showing an error code.",
        "The cooling is not sufficient.",
        "The machine stopped working.",
    ],
)
def test_normal_messages_do_not_detect_hazard(message):
    is_hazard, reason = detect_hazard(message)

    assert is_hazard is False
    assert reason == ""
