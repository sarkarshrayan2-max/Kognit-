import time

from app.services.management.mfa import (
    build_otpauth_uri,
    compute_totp,
    consume_recovery_code,
    decrypt_secret,
    encrypt_secret,
    generate_recovery_codes,
    generate_totp_secret,
    verify_totp_code,
)


def test_totp_encrypt_decrypt_and_verify():
    secret = generate_totp_secret()
    enc = encrypt_secret(secret)
    assert enc != secret
    assert decrypt_secret(enc) == secret
    assert decrypt_secret("not-a-valid-fernet-token") is None

    now = time.time()
    code = compute_totp(secret, for_time=now)
    assert len(code) == 6 and code.isdigit()
    assert verify_totp_code(secret, code, now_ts=now) is True
    assert verify_totp_code(secret, "000000" if code != "000000" else "111111", now_ts=now) is False

    uri = build_otpauth_uri(secret, "admin@kognit.local")
    assert uri.startswith("otpauth://totp/")
    assert secret in uri


def test_totp_replay_prevention(monkeypatch):
    used = set()

    class _FakeRedis:
        def set(self, key, _val, nx=False, ex=None):
            if nx and key in used:
                return False
            used.add(key)
            return True

    monkeypatch.setattr("app.services.management.mfa._get_redis", lambda: _FakeRedis())
    secret = generate_totp_secret()
    now = time.time()
    code = compute_totp(secret, for_time=now)

    assert verify_totp_code(secret, code, user_id="u1", now_ts=now) is True
    # Replaying same TOTP step must be rejected
    assert verify_totp_code(secret, code, user_id="u1", now_ts=now) is False


def test_recovery_codes_hashed_and_single_use():
    plain, hashed = generate_recovery_codes(4)
    assert len(plain) == 4 and len(hashed) == 4
    assert all(p not in hashed for p in plain)

    ok, remaining = consume_recovery_code(hashed, plain[0])
    assert ok is True
    assert len(remaining) == 3

    # Cannot reuse consumed recovery code
    ok_again, remaining_again = consume_recovery_code(remaining, plain[0])
    assert ok_again is False
    assert len(remaining_again) == 3
