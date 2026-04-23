# QEMU Console Bridge

A tool for bidirectional console access to QEMU virtual machines, enabling programmatic interaction with VM consoles for development, debugging, and automation.

## Overview

QEMU Console Bridge provides direct read/write access to QEMU VM serial consoles, eliminating the need for VNC or SSH access during VM development and debugging.

## Key Features

- 🔄 **Bidirectional Console Access** - Read from and write to VM console programmatically
- 🚀 **No Network Dependencies** - Works from boot, doesn't require SSH or networking
- 🔧 **Development Focused** - Perfect for debugging boot processes, init systems, and early system issues
- 🌐 **Universal Compatibility** - Works with any QEMU VM regardless of OS
- 📡 **Real-time Interaction** - Live console session with the VM

## Use Cases

- **Operating System Development** - Debug boot processes and kernel issues
- **Init System Development** - Test and debug PID 1 replacements
- **Embedded Systems** - Console access without physical serial connections
- **Automated Testing** - Script VM interactions for CI/CD
- **System Recovery** - Emergency access when SSH/networking fails

## Quick Start

### 1. Start QEMU with Console Bridge Support

```bash
# Start your VM with serial console redirected to Unix socket
qemu-system-x86_64 \
    -drive file=your-vm.qcow2,format=qcow2 \
    -serial unix:/tmp/vm-console.sock,server,nowait \
    -nographic \
    # ... other QEMU options
```

### 2. Connect to Console

```bash
# Interactive console session
./src/console-bridge.py /tmp/vm-console.sock

# Send single command
./src/console-bridge.py /tmp/vm-console.sock --command "ls -la"

# Automated script interaction
./src/console-bridge.py /tmp/vm-console.sock --script setup-vm.txt
```

### 3. Programmatic Usage

```python
from src.qemu_console import QEMUConsole

with QEMUConsole('/tmp/vm-console.sock') as console:
    # Send commands
    console.send_command('login root')
    console.send_command('echo "Hello from VM!"')

    # Read output
    output = console.read_until('# ')
    print(f"VM responded: {output}")
```

## Architecture

```
┌─────────────────┐    Unix Socket    ┌──────────────────┐
│   Your Script   │◄─────────────────►│   QEMU VM        │
│                 │                   │   Serial Console │
└─────────────────┘                   └──────────────────┘
        ▲
        │ Python API
        ▼
┌─────────────────┐
│ Console Bridge  │
│ Library         │
└─────────────────┘
```

## Project Status

🚧 **In Development** - Initial implementation in progress

## Contributing

This project is designed to be a simple, focused tool for QEMU VM console access. Contributions welcome!

## License

MIT License - See LICENSE file for details