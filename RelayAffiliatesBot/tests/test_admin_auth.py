from app.admin.auth import is_password_configured, save_admin_password, verify_admin_password


def test_admin_password_is_hashed_and_can_be_verified(tmp_path):
    password_file = tmp_path / "admin_password.json"
    assert not is_password_configured(password_file)

    save_admin_password("uma-senha-forte-123", password_file)

    assert is_password_configured(password_file)
    assert verify_admin_password("uma-senha-forte-123", password_file)
    assert not verify_admin_password("senha-incorreta", password_file)
    assert "uma-senha-forte-123" not in password_file.read_text(encoding="utf-8")


def test_admin_password_requires_at_least_twelve_characters(tmp_path):
    import pytest

    with pytest.raises(ValueError):
        save_admin_password("curta", tmp_path / "admin_password.json")
