import socket
import pytest
from server import find_ephemeral_port

def test_find_ephemeral_port():
    port = find_ephemeral_port()
    assert isinstance(port, int)
    assert 1024 <= port <= 65535
    
    # Verify port is usable
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', port))
