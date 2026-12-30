
from src.core.exceptions import FlowError


def test_flow_error():

    error = FlowError(
        404,
        "Space not found",
    )

    assert error.status_code == 404
    assert error.message == "Space not found"
    assert error.missing is None


def test_flow_error_detail():

    error = FlowError(
        403,
        "Access denied",
    )

    assert error.detail == "Access denied"


def test_flow_error_with_missing():

    error = FlowError(
        422,
        "Add the required evidence.",
        missing=["evidence"],
    )

    assert error.detail == {
        "message": "Add the required evidence.",
        "missing": ["evidence"],
    }


def test_flow_error_with_empty_missing():

    error = FlowError(
        409,
        "Gate validation failed",
        missing=[],
    )

    assert error.detail == {
        "message": "Gate validation failed",
        "missing": [],
    }


def test_flow_error_string():

    error = FlowError(
        404,
        "Space not found",
    )

    assert str(error) == "Space not found"
