import os
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

ALGORITHM = "HS256"

_INSECURE_DEFAULTS = {"", "carebridge-secret-key", "changeme", "secret"}


def _load_secret_key() -> str:
    env_secret = (os.environ.get("CAREBRIDGE_SECRET_KEY") or "").strip()
    is_prod = (
        os.environ.get("RENDER", "").strip().lower() == "true"
        or os.environ.get("ENVIRONMENT", "").strip().lower() in ("production", "prod")
        or os.environ.get("APP_ENV", "").strip().lower() in ("production", "prod")
        or os.environ.get("CAREBRIDGE_ENV", "").strip().lower() in ("production", "prod")
    )

    if is_prod and env_secret in _INSECURE_DEFAULTS:
        raise RuntimeError(
            "CAREBRIDGE_SECRET_KEY must be set to a strong, non-default secret in production."
        )

    if env_secret:
        return env_secret

    # Local development / test fallback only (never used when production env flags are set)
    return "carebridge-local-dev-secret"


SECRET_KEY = _load_secret_key()

security = HTTPBearer(auto_error=True)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    token = credentials.credentials

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("user_id")
        role = payload.get("role")

        if user_id is None or role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return {
            "user_id": int(user_id),
            "role": role,
        }

    except (JWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_caregiver(current_user=Depends(get_current_user)):
    if current_user["role"] != "caregiver":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Caregiver access required",
        )

    return current_user


def require_patient(current_user=Depends(get_current_user)):
    if current_user["role"] != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient access required",
        )

    return current_user
