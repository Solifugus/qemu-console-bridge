#!/usr/bin/env python3
"""
Example: YakirOS Development and Debugging

This example demonstrates how to use QEMU Console Bridge for YakirOS development,
including boot configuration fixes, component testing, and system debugging.
"""

import sys
import time
from pathlib import Path

# Add src directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from qemu_console import QEMUConsole


def fix_yakiros_boot_config(console: QEMUConsole) -> bool:
    """Fix YakirOS boot configuration directly via console."""
    print("🔧 Fixing YakirOS boot configuration...")

    commands = [
        # Mount the disk
        "mkdir -p /mnt/disk",
        "mount /dev/sda3 /mnt/disk",
        "mount /dev/sda1 /mnt/disk/boot",

        # Show current boot config
        "echo '=== Current boot config ==='",
        "cat /mnt/disk/boot/extlinux.conf",

        # Fix the boot configuration
        "sed -i '/APPEND.*console=ttyS0,115200/ { /init=\\/sbin\\/graph-resolver/! s/$/ init=\\/sbin\\/graph-resolver/ }' /mnt/disk/boot/extlinux.conf",

        # Verify the fix
        "echo '=== Updated boot config ==='",
        "cat /mnt/disk/boot/extlinux.conf",

        # Ensure YakirOS config exists
        "mkdir -p /mnt/disk/tmp/yakiros/graph.d",
        "ls -la /mnt/disk/tmp/yakiros/graph.d/",

        # Unmount
        "umount /mnt/disk/boot",
        "umount /mnt/disk",

        "echo '✅ Boot configuration fixed!'"
    ]

    for cmd in commands:
        print(f"Running: {cmd}")
        console.send_command(cmd)
        time.sleep(1.0)

        # Show output
        output = console.read_output(timeout=2.0)
        for line in output:
            print(f"  {line}")

    return True


def test_yakiros_components(console: QEMUConsole) -> bool:
    """Test YakirOS components after boot."""
    print("🧪 Testing YakirOS components...")

    test_commands = [
        # Check if YakirOS is running as PID 1
        "ps aux | head -5",

        # Test graphctl
        "graphctl status",

        # Check network configuration
        "ip addr show",

        # Test component readiness
        "graphctl readiness",

        # Check YakirOS logs (if available)
        "dmesg | grep graph-resolver",
    ]

    for cmd in test_commands:
        print(f"\n💻 {cmd}")
        console.send_command(cmd)
        time.sleep(2.0)

        output = console.read_output(timeout=3.0)
        for line in output:
            print(f"  {line}")

    return True


def interactive_yakiros_debug(console: QEMUConsole):
    """Interactive debugging session with YakirOS."""
    print("\n🔍 Interactive YakirOS debugging session")
    print("Type 'help' for commands, 'exit' to quit")

    while True:
        try:
            user_input = input("yakiros-debug> ").strip()

            if user_input.lower() in ['exit', 'quit']:
                break
            elif user_input.lower() == 'help':
                print("""
Available commands:
  status     - Show YakirOS component status
  logs       - Show YakirOS logs
  network    - Show network configuration
  processes  - Show running processes
  boot-fix   - Fix boot configuration
  test       - Run component tests
  exit       - Exit debug session
                """)
            elif user_input == 'status':
                console.send_command('graphctl status')
                time.sleep(1.0)
            elif user_input == 'logs':
                console.send_command('dmesg | grep graph-resolver | tail -20')
                time.sleep(1.0)
            elif user_input == 'network':
                console.send_command('ip addr show && ip route show')
                time.sleep(1.0)
            elif user_input == 'processes':
                console.send_command('ps aux | head -10')
                time.sleep(1.0)
            elif user_input == 'boot-fix':
                fix_yakiros_boot_config(console)
                continue  # Skip output display for this command
            elif user_input == 'test':
                test_yakiros_components(console)
                continue  # Skip output display for this command
            elif user_input:
                console.send_command(user_input)
                time.sleep(1.0)

            # Show output
            output = console.read_output(timeout=2.0)
            for line in output:
                print(f"  {line}")

        except KeyboardInterrupt:
            break
        except EOFError:
            break


def main():
    """Main YakirOS debugging workflow."""
    socket_path = "/tmp/yakiros-console.sock"

    print("🚀 YakirOS Development Console")
    print("=" * 50)

    try:
        with QEMUConsole(socket_path) as console:
            print(f"🔗 Connected to YakirOS console: {socket_path}")

            # Wait for system to boot
            print("⏳ Waiting for system to boot...")
            if console.wait_for_login(timeout=60.0):
                print("✅ System booted successfully")

                # Attempt login
                if console.login("root", "", timeout=30.0):
                    print("✅ Logged in successfully")

                    # Run interactive debugging
                    interactive_yakiros_debug(console)

                else:
                    print("❌ Login failed")
                    return 1
            else:
                print("❌ System boot timeout")
                return 1

    except ConnectionError as e:
        print(f"❌ Connection failed: {e}")
        print("💡 Make sure QEMU is running with:")
        print("   -serial unix:/tmp/yakiros-console.sock,server,nowait")
        return 1

    print("👋 YakirOS debugging session complete")
    return 0


if __name__ == '__main__':
    sys.exit(main())