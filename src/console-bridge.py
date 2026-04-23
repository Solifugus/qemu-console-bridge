#!/usr/bin/env python3
"""
QEMU Console Bridge - Command Line Interface

Interactive and scripted access to QEMU VM consoles.
"""

import sys
import argparse
import time
import signal
from pathlib import Path

# Add src directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

from qemu_console import QEMUConsole


class InteractiveConsole:
    """Interactive console session with QEMU VM."""

    def __init__(self, console: QEMUConsole):
        self.console = console
        self.running = True

    def start(self):
        """Start interactive session."""
        print("🔗 Connected to QEMU console")
        print("💡 Type 'exit' or Ctrl+C to quit, 'help' for commands")
        print("─" * 50)

        # Set up signal handler
        signal.signal(signal.SIGINT, self._signal_handler)

        try:
            while self.running:
                try:
                    # Get user input
                    user_input = input("console> ").strip()

                    if user_input.lower() in ['exit', 'quit']:
                        break
                    elif user_input.lower() == 'help':
                        self._show_help()
                    elif user_input.startswith('!'):
                        self._handle_bridge_command(user_input[1:])
                    elif user_input:
                        # Send to VM console
                        self.console.send_command(user_input)
                        time.sleep(0.1)  # Brief pause for output
                        self._show_output()

                except EOFError:
                    break
                except KeyboardInterrupt:
                    break

        finally:
            print("\n👋 Disconnecting from console...")

    def _show_output(self, timeout: float = 2.0):
        """Show console output."""
        lines = self.console.read_output(timeout=timeout)
        for line in lines:
            print(f"  {line}")

    def _show_help(self):
        """Show help message."""
        help_text = """
🔧 Console Bridge Commands:
  help           - Show this help
  exit/quit      - Exit console bridge
  !login [user]  - Attempt to login (default: root)
  !wait-login    - Wait for login prompt
  !read [time]   - Read output for specified seconds
  !clear         - Clear output buffer

💻 All other input is sent directly to the VM console.
        """.strip()
        print(help_text)

    def _handle_bridge_command(self, command: str):
        """Handle bridge-specific commands."""
        parts = command.split()
        cmd = parts[0].lower()

        if cmd == 'login':
            username = parts[1] if len(parts) > 1 else 'root'
            print(f"🔐 Attempting login as {username}...")
            success = self.console.login(username)
            print(f"{'✅' if success else '❌'} Login {'successful' if success else 'failed'}")

        elif cmd == 'wait-login':
            print("⏳ Waiting for login prompt...")
            success = self.console.wait_for_login()
            print(f"{'✅' if success else '❌'} Login prompt {'detected' if success else 'timeout'}")

        elif cmd == 'read':
            timeout = float(parts[1]) if len(parts) > 1 else 5.0
            print(f"👁️  Reading output for {timeout} seconds...")
            self._show_output(timeout=timeout)

        elif cmd == 'clear':
            # Clear output queue
            self.console.read_output(timeout=0.1)
            print("🗑️  Output buffer cleared")

        else:
            print(f"❌ Unknown bridge command: {cmd}")

    def _signal_handler(self, signum, frame):
        """Handle Ctrl+C gracefully."""
        self.running = False


def run_script(console: QEMUConsole, script_file: str):
    """Run a script file against the console."""
    try:
        with open(script_file, 'r') as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"❌ Script file not found: {script_file}")
        return False

    print(f"📜 Running script: {script_file}")
    print("─" * 50)

    for line_num, line in enumerate(lines, 1):
        line = line.strip()

        # Skip empty lines and comments
        if not line or line.startswith('#'):
            continue

        print(f"[{line_num:3d}] {line}")

        # Handle special commands
        if line.startswith('WAIT '):
            seconds = float(line.split()[1])
            print(f"      ⏳ Waiting {seconds} seconds...")
            time.sleep(seconds)

        elif line.startswith('EXPECT '):
            pattern = line[7:].strip()
            print(f"      👁️  Waiting for pattern: {pattern}")
            output = console.read_until_pattern(pattern, timeout=30.0)
            if pattern not in output:
                print(f"      ❌ Pattern not found!")
                return False

        else:
            # Send command to console
            console.send_command(line)
            time.sleep(0.5)  # Wait for execution

            # Show output
            output_lines = console.read_output(timeout=2.0)
            for output_line in output_lines:
                print(f"      {output_line}")

    print("─" * 50)
    print("✅ Script completed")
    return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="QEMU Console Bridge - Bidirectional VM console access",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Interactive console session
  %(prog)s /tmp/vm-console.sock

  # Send single command
  %(prog)s /tmp/vm-console.sock --command "ls -la"

  # Run automated script
  %(prog)s /tmp/vm-console.sock --script setup.txt

  # Login and run command
  %(prog)s /tmp/vm-console.sock --login root --command "ps aux"
        """
    )

    parser.add_argument('socket_path',
                       help='Path to QEMU console Unix socket')

    parser.add_argument('-c', '--command',
                       help='Send single command and exit')

    parser.add_argument('-s', '--script',
                       help='Run script file')

    parser.add_argument('-l', '--login',
                       help='Attempt to login as specified user')

    parser.add_argument('-t', '--timeout', type=float, default=30.0,
                       help='Default timeout for operations (seconds)')

    parser.add_argument('-v', '--verbose', action='store_true',
                       help='Verbose output')

    args = parser.parse_args()

    # Check if socket exists
    socket_path = Path(args.socket_path)
    if not socket_path.exists():
        print(f"❌ Socket not found: {args.socket_path}")
        print("💡 Make sure QEMU is running with: -serial unix:/path/to/socket,server,nowait")
        return 1

    # Connect to console
    console = QEMUConsole(args.socket_path, timeout=args.timeout)

    try:
        with console:
            print(f"🔗 Connected to QEMU console: {args.socket_path}")

            # Handle login if requested
            if args.login:
                print(f"🔐 Logging in as {args.login}...")
                if not console.login(args.login):
                    print("❌ Login failed")
                    return 1
                print("✅ Login successful")

            # Handle single command
            if args.command:
                print(f"💻 Executing: {args.command}")
                output = console.execute_command(args.command)
                print(output)
                return 0

            # Handle script execution
            if args.script:
                success = run_script(console, args.script)
                return 0 if success else 1

            # Interactive mode
            interactive = InteractiveConsole(console)
            interactive.start()

    except ConnectionError as e:
        print(f"❌ Connection failed: {e}")
        return 1
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return 1

    return 0


if __name__ == '__main__':
    sys.exit(main())