"""
Regression test for the privilege-escalation defect in self-service
registration.

POST /api/v1/auth/register is public, and UserCreate accepts a caller-supplied
`role` whose validator explicitly permits "admin". That value was written
straight to the database, so anyone could create an administrator account:

    curl -X POST .../api/v1/auth/register \
         -d '{"email":"a@b.c","password":"pw12345678","role":"admin"}'

`register_user` must now always produce a viewer.
"""

import inspect

import pytest

from app.services import auth_service


def test_register_user_hardcodes_viewer_role():
    """
    Static guard: the User(...) construction inside register_user must not
    read the caller-supplied role.

    This is asserted against the source because the alternative is a full
    database fixture, and the property we care about (the request value never
    reaching the column) is visible in the code.
    """
    src = inspect.getsource(auth_service.register_user)
    assert 'role="viewer"' in src, "register_user must force the viewer role"
    assert "role=user_data.role" not in src, (
        "register_user must not persist the caller-supplied role: "
        "/auth/register is a public endpoint"
    )


def test_register_user_logs_privileged_attempts():
    src = inspect.getsource(auth_service.register_user)
    assert "requested_role" in src, (
        "a privileged role request should be recorded, not silently dropped"
    )


@pytest.mark.parametrize("role", ["admin", "planner", "emergency"])
def test_schema_still_accepts_role_but_service_ignores_it(role):
    """
    UserCreate keeps the field for admin-initiated creation flows; the
    guarantee lives in the service layer.
    """
    from app.schemas.user import UserCreate

    payload = UserCreate(
        email="attacker@example.com",
        password="password12345",
        role=role,
    )
    assert payload.role == role  # schema permits it...

    src = inspect.getsource(auth_service.register_user)
    assert 'role="viewer"' in src  # ...but the service overrides it
