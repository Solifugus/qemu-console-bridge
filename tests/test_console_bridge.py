#!/usr/bin/env python3
"""
Basic tests for QEMU Console Bridge functionality.

These tests assume a running QEMU VM with console socket available.
"""

import sys
import time
import tempfile
import socket
import threading
from pathlib import Path

# Add src directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from qemu_console import QEMUConsole


class MockQEMUSocket:
    """Mock QEMU socket for testing."""

    def __init__(self, socket_path):
        self.socket_path = socket_path
        self.server_socket = None
        self.client_socket = None
        self.responses = []
        self.running = False

    def start(self):
        """Start mock socket server."""
        self.server_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.server_socket.bind(self.socket_path)
        except OSError:
            # Socket might already exist
            import os
            os.unlink(self.socket_path)
            self.server_socket.bind(self.socket_path)

        self.server_socket.listen(1)
        self.running = True

        # Accept connections in background
        threading.Thread(target=self._accept_connections, daemon=True).start()

    def _accept_connections(self):
        """Accept and handle connections."""
        while self.running:
            try:
                client, addr = self.server_socket.accept()
                self.client_socket = client
                self._handle_client(client)
            except:
                break

    def _handle_client(self, client):
        """Handle client connection."""
        while self.running:
            try:
                data = client.recv(1024)
                if not data:
                    break

                # Echo received data with a simple response
                command = data.decode('utf-8').strip()
                if command:
                    response = f"Mock response to: {command}\n"
                    client.send(response.encode('utf-8'))

            except:
                break

    def stop(self):
        """Stop mock server."""
        self.running = False
        if self.client_socket:
            self.client_socket.close()
        if self.server_socket:
            self.server_socket.close()

        # Clean up socket file
        try:
            import os
            os.unlink(self.socket_path)
        except:
            pass


def test_basic_connection():
    """Test basic connection to console."""
    print("🧪 Test: Basic Connection")

    with tempfile.NamedTemporaryFile(suffix='.sock', delete=False) as f:
        socket_path = f.name

    # Remove the file so socket can bind to it
    import os
    os.unlink(socket_path)

    mock_server = MockQEMUSocket(socket_path)
    mock_server.start()

    try:
        time.sleep(0.1)  # Let server start

        console = QEMUConsole(socket_path, timeout=5.0)
        success = console.connect()

        assert success, "Should be able to connect to console"

        console.disconnect()
        print("✅ Basic connection test passed")

    finally:
        mock_server.stop()


def test_send_command():
    """Test sending commands to console."""
    print("🧪 Test: Send Command")

    with tempfile.NamedTemporaryFile(suffix='.sock', delete=False) as f:
        socket_path = f.name

    # Remove the file so socket can bind to it
    import os
    os.unlink(socket_path)

    mock_server = MockQEMUSocket(socket_path)
    mock_server.start()

    try:
        time.sleep(0.1)  # Let server start

        with QEMUConsole(socket_path, timeout=5.0) as console:
            # Send a test command
            success = console.send_command("echo hello")
            assert success, "Should be able to send command"

            time.sleep(0.1)  # Let command process

            # Read response
            output = console.read_output(timeout=2.0)
            assert len(output) > 0, "Should receive response"

            print(f"   Received: {output}")
            print("✅ Send command test passed")

    finally:
        mock_server.stop()


def test_console_context_manager():
    """Test console as context manager."""
    print("🧪 Test: Context Manager")

    with tempfile.NamedTemporaryFile(suffix='.sock', delete=False) as f:
        socket_path = f.name

    # Remove the file so socket can bind to it
    import os
    os.unlink(socket_path)

    mock_server = MockQEMUSocket(socket_path)
    mock_server.start()

    try:
        time.sleep(0.1)  # Let server start

        # Test context manager
        with QEMUConsole(socket_path, timeout=5.0) as console:
            assert console.socket is not None, "Console should be connected"

        # Should be disconnected after context
        assert console.socket is None, "Console should be disconnected"

        print("✅ Context manager test passed")

    finally:
        mock_server.stop()


def run_integration_test(socket_path):
    """Run integration test with real QEMU VM."""
    print(f"🧪 Integration Test: {socket_path}")

    if not Path(socket_path).exists():
        print("⚠️  Socket not found - skipping integration test")
        print(f"   To run integration test, start QEMU with:")
        print(f"   -serial unix:{socket_path},server,nowait")
        return

    try:
        with QEMUConsole(socket_path, timeout=10.0) as console:
            print("✅ Connected to real QEMU console")

            # Try to read some output
            output = console.read_output(timeout=3.0)
            if output:
                print(f"   Recent output: {len(output)} lines")
                for line in output[-3:]:  # Show last 3 lines
                    print(f"   > {line}")

            # Try sending a simple command (if system is ready)
            console.send_command("")  # Empty line
            time.sleep(1.0)

            response = console.read_output(timeout=2.0)
            if response:
                print(f"   Command response: {len(response)} lines")

            print("✅ Integration test completed")

    except ConnectionError:
        print("⚠️  Could not connect to console - VM might not be running")


def main():
    """Run all tests."""
    print("🚀 QEMU Console Bridge Tests")
    print("=" * 40)

    # Run unit tests
    try:
        test_basic_connection()
        test_send_command()
        test_console_context_manager()
        print("\n✅ All unit tests passed!")

    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        return 1

    # Run integration test if socket is available
    print("\n" + "=" * 40)
    integration_socket = "/tmp/yakiros-console.sock"
    run_integration_test(integration_socket)

    print("\n🎉 Test suite completed!")
    return 0


if __name__ == '__main__':
    sys.exit(main())