import pytest

from finstream_api.security.policies import (
    TRANSACTIONS_READ,
    TRANSACTIONS_WRITE,
    UnknownRoleError,
    permissions_for_roles,
)


def test_administrator_can_read_and_write():
    """Verify Administrator role has both read and write permissions."""
    permissions = permissions_for_roles(
        {"Administrator"},
        environment="development",
    )

    assert permissions == {TRANSACTIONS_READ, TRANSACTIONS_WRITE}


@pytest.mark.parametrize(
    "role",
    [
        "Data Engineer",
        "Risk Analyst",
        "Finance Analyst",
        "Read-only Viewer",
    ],
)
def test_read_only_roles_receive_read_permission(role):
    """Verify read-only roles only have read permission."""
    permissions = permissions_for_roles(
        {role},
        environment="development",
    )

    assert permissions == {TRANSACTIONS_READ}


@pytest.mark.parametrize("environment", ["development", "test"])
def test_developer_can_write_in_development_and_test(environment):
    """Verify Developer role has write permission in development and test."""
    permissions = permissions_for_roles(
        {"Developer"},
        environment=environment,
    )

    assert permissions == {TRANSACTIONS_READ, TRANSACTIONS_WRITE}


@pytest.mark.parametrize("environment", ["production", "non-production"])
def test_developer_cannot_write_outside_development_and_test(environment):
    """Verify Developer role does not have write permission outside development and test."""
    permissions = permissions_for_roles(
        {"Developer"},
        environment=environment,
    )

    assert permissions == {TRANSACTIONS_READ}


def test_unknown_role_is_rejected():
    """Verify that an unknown role raises UnknownRoleError."""
    with pytest.raises(UnknownRoleError):
        permissions_for_roles(
            {"Unapproved Role"},
            environment="development",
        )
