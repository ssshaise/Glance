import os
import hmac
from typing import Optional
from fastapi import Request, HTTPException, Security, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security_scheme = HTTPBearer(auto_error=False)

def get_ipc_token() -> str:
    return os.environ.get("GLANCE_IPC_TOKEN", "")

def verify_bearer_token(credentials: Optional[HTTPAuthorizationCredentials] = Security(security_scheme)):
    ipc_token = get_ipc_token()
    # In test environments or when GLANCE_IPC_TOKEN is explicitly configured, enforce token
    if ipc_token:
        if not credentials or not credentials.credentials or not hmac.compare_digest(credentials.credentials, ipc_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing cross-process authentication token."
            )

def verify_websocket_connection(
    websocket,
    token: str,
    host_header: str,
    bound_port: int,
    origin_header: Optional[str]
) -> bool:
    ipc_token = get_ipc_token()
    if ipc_token and not hmac.compare_digest(token, ipc_token):
        return False
        
    # Guard against CSWSH: Validate exact host header loopback port alignment
    expected_host = f"127.0.0.1:{bound_port}"
    if host_header and host_header != expected_host and host_header != f"localhost:{bound_port}":
        return False
        
    # Validate WebSocket origin source domain
    if origin_header and origin_header not in ["null", "file://", "app://"] and not origin_header.startswith("http://localhost:") and not origin_header.startswith("http://127.0.0.1:"):
        return False

    return True
