#!/usr/bin/env python3
"""
QEMU Console Bridge - Core Library

Provides programmatic bidirectional access to QEMU VM serial consoles
via Unix domain sockets.
"""

import socket
import select
import time
import threading
import queue
from typing import Optional, Callable, List
import re


class QEMUConsole:
    """
    Bidirectional interface to QEMU VM serial console.

    Handles reading from and writing to QEMU VM console via Unix socket,
    with support for command execution, output parsing, and interactive sessions.
    """

    def __init__(self, socket_path: str, timeout: float = 30.0):
        """
        Initialize console connection.

        Args:
            socket_path: Path to QEMU Unix socket (e.g., /tmp/vm-console.sock)
            timeout: Default timeout for operations in seconds
        """
        self.socket_path = socket_path
        self.timeout = timeout
        self.socket = None
        self.output_queue = queue.Queue()
        self.reader_thread = None
        self._stop_reading = False

    def connect(self) -> bool:
        """
        Connect to QEMU console socket.

        Returns:
            True if connection successful, False otherwise
        """
        try:
            self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.socket.connect(self.socket_path)
            self.socket.settimeout(1.0)  # Non-blocking with timeout

            # Start background reader thread
            self._stop_reading = False
            self.reader_thread = threading.Thread(target=self._read_loop, daemon=True)
            self.reader_thread.start()

            return True
        except Exception as e:
            print(f"Failed to connect to {self.socket_path}: {e}")
            return False

    def disconnect(self):
        """Disconnect from console and cleanup."""
        self._stop_reading = True
        if self.reader_thread:
            self.reader_thread.join(timeout=2.0)
        if self.socket:
            self.socket.close()
            self.socket = None

    def _read_loop(self):
        """Background thread for reading console output."""
        buffer = b""

        while not self._stop_reading and self.socket:
            try:
                ready, _, _ = select.select([self.socket], [], [], 0.5)
                if ready:
                    data = self.socket.recv(4096)
                    if not data:
                        break

                    buffer += data

                    # Process complete lines
                    while b'\n' in buffer:
                        line, buffer = buffer.split(b'\n', 1)
                        try:
                            decoded_line = line.decode('utf-8', errors='replace')
                            self.output_queue.put(decoded_line)
                        except UnicodeDecodeError:
                            self.output_queue.put(line.decode('latin-1'))

            except socket.timeout:
                continue
            except Exception as e:
                if not self._stop_reading:
                    print(f"Console read error: {e}")
                break

    def send_command(self, command: str, wait_for_prompt: bool = True) -> bool:
        """
        Send command to console.

        Args:
            command: Command to send
            wait_for_prompt: Whether to wait for command to complete

        Returns:
            True if command sent successfully
        """
        if not self.socket:
            return False

        try:
            # Send command with newline
            command_bytes = (command + '\n').encode('utf-8')
            self.socket.sendall(command_bytes)
            return True
        except Exception as e:
            print(f"Failed to send command '{command}': {e}")
            return False

    def read_output(self, timeout: Optional[float] = None) -> List[str]:
        """
        Read available output lines.

        Args:
            timeout: Timeout in seconds (uses default if None)

        Returns:
            List of output lines
        """
        if timeout is None:
            timeout = self.timeout

        lines = []
        deadline = time.time() + timeout

        while time.time() < deadline:
            try:
                line = self.output_queue.get(timeout=0.1)
                lines.append(line)
            except queue.Empty:
                if lines:  # Got some output, return it
                    break
                continue

        return lines

    def read_until_pattern(self, pattern: str, timeout: Optional[float] = None) -> str:
        """
        Read output until a pattern is found.

        Args:
            pattern: Regex pattern to match (e.g., r'# $' for shell prompt)
            timeout: Timeout in seconds

        Returns:
            Accumulated output up to and including the pattern
        """
        if timeout is None:
            timeout = self.timeout

        regex = re.compile(pattern)
        accumulated = ""
        deadline = time.time() + timeout

        while time.time() < deadline:
            lines = self.read_output(timeout=1.0)
            for line in lines:
                accumulated += line + "\n"
                if regex.search(line):
                    return accumulated

        return accumulated

    def execute_command(self, command: str, timeout: Optional[float] = None) -> str:
        """
        Execute command and return output.

        Args:
            command: Command to execute
            timeout: Timeout in seconds

        Returns:
            Command output
        """
        self.send_command(command)
        # Wait a bit for command to execute
        time.sleep(0.2)
        return '\n'.join(self.read_output(timeout=timeout))

    def wait_for_login(self, timeout: float = 60.0) -> bool:
        """
        Wait for login prompt to appear.

        Args:
            timeout: Timeout in seconds

        Returns:
            True if login prompt detected
        """
        login_patterns = [
            r'login:\s*$',
            r'Username:\s*$',
            r'user:\s*$',
            r'#\s*$',  # Already logged in
            r'\$\s*$'  # Shell prompt
        ]

        deadline = time.time() + timeout
        while time.time() < deadline:
            lines = self.read_output(timeout=2.0)
            for line in lines:
                for pattern in login_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        return True
        return False

    def login(self, username: str = "root", password: str = "", timeout: float = 30.0) -> bool:
        """
        Attempt to login to the system.

        Args:
            username: Username to login with
            password: Password (empty string for no password)
            timeout: Timeout in seconds

        Returns:
            True if login successful
        """
        if not self.wait_for_login(timeout):
            return False

        # Send username
        self.send_command(username)
        time.sleep(1.0)

        # Send password if required
        if password:
            # Look for password prompt
            output = self.read_until_pattern(r'Password:', timeout=10.0)
            if "Password:" in output:
                self.send_command(password)
                time.sleep(1.0)

        # Check if we got a shell prompt
        self.send_command("")  # Send empty line
        output = self.read_until_pattern(r'[#$]\s*$', timeout=10.0)
        return bool(re.search(r'[#$]\s*$', output))

    def __enter__(self):
        """Context manager entry."""
        if not self.connect():
            raise ConnectionError(f"Could not connect to {self.socket_path}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()