import pytest
from app.guardrails.safety import validate_user_input


def test_blocks_dangerous_command():
    with pytest.raises(ValueError):
        validate_user_input("please run rm -rf /")


def test_allows_normal_question():
    validate_user_input("Where is authentication handled?")
