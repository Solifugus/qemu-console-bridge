#!/bin/bash
#
# Example: Launch QEMU with Console Bridge Support
#
# This script demonstrates how to launch QEMU VMs with console bridge
# support for development and debugging.
#

set -e

# Configuration
VM_DISK="${1:-yakiros-vm.qcow2}"
CONSOLE_SOCKET="/tmp/yakiros-console.sock"
MEMORY="2048"
CPUS="2"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}🚀 Launching QEMU with Console Bridge Support${NC}"
echo "=============================================="

# Check if VM disk exists
if [ ! -f "$VM_DISK" ]; then
    echo -e "${YELLOW}⚠️  VM disk not found: $VM_DISK${NC}"
    echo "Please provide path to your VM disk as first argument:"
    echo "  $0 /path/to/your/vm.qcow2"
    exit 1
fi

# Remove old socket if it exists
if [ -S "$CONSOLE_SOCKET" ]; then
    echo "🗑️  Removing old console socket..."
    rm -f "$CONSOLE_SOCKET"
fi

echo -e "${GREEN}📁 VM Disk:${NC} $VM_DISK"
echo -e "${GREEN}🔌 Console Socket:${NC} $CONSOLE_SOCKET"
echo -e "${GREEN}💾 Memory:${NC} ${MEMORY}MB"
echo -e "${GREEN}🔧 CPUs:${NC} $CPUS"
echo ""

echo "🔄 Starting QEMU with console bridge support..."

# Launch QEMU with console bridge support
qemu-system-x86_64 \
    -m "$MEMORY" \
    -smp "$CPUS" \
    -enable-kvm \
    -drive file="$VM_DISK",format=qcow2 \
    -netdev user,id=net0,hostfwd=tcp::2222-:22,hostfwd=tcp::8080-:8080 \
    -device virtio-net,netdev=net0 \
    -serial unix:"$CONSOLE_SOCKET",server,nowait \
    -nographic &

QEMU_PID=$!
echo "✅ QEMU started with PID: $QEMU_PID"

# Wait for socket to be created
echo "⏳ Waiting for console socket to be ready..."
for i in {1..30}; do
    if [ -S "$CONSOLE_SOCKET" ]; then
        echo -e "${GREEN}✅ Console socket ready!${NC}"
        break
    fi
    sleep 1
    if [ $i -eq 30 ]; then
        echo "❌ Timeout waiting for console socket"
        kill $QEMU_PID 2>/dev/null || true
        exit 1
    fi
done

echo ""
echo -e "${BLUE}🎉 QEMU VM is now running with console bridge support!${NC}"
echo ""
echo "📡 Console Access:"
echo "  Interactive: $(dirname $0)/../src/console-bridge.py $CONSOLE_SOCKET"
echo "  YakirOS Debug: $(dirname $0)/yakiros-debug.py"
echo "  Python API: QEMUConsole('$CONSOLE_SOCKET')"
echo ""
echo "🌐 Network Access:"
echo "  SSH: ssh -p 2222 root@localhost"
echo "  HTTP: http://localhost:8080"
echo ""
echo "🔧 VM Management:"
echo "  Stop VM: kill $QEMU_PID"
echo "  VM PID: $QEMU_PID"
echo ""
echo "💡 Example Commands:"
echo "  # Interactive console"
echo "  $(dirname $0)/../src/console-bridge.py $CONSOLE_SOCKET"
echo ""
echo "  # Send single command"
echo "  $(dirname $0)/../src/console-bridge.py $CONSOLE_SOCKET --command 'ps aux'"
echo ""
echo "  # Login and run command"
echo "  $(dirname $0)/../src/console-bridge.py $CONSOLE_SOCKET --login root --command 'graphctl status'"
echo ""

# Save PID for cleanup
echo $QEMU_PID > /tmp/qemu-console-bridge.pid

echo "Press Ctrl+C to stop the VM, or run 'kill $QEMU_PID'"
echo "VM will continue running in the background."