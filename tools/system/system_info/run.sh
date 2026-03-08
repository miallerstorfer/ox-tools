#!/bin/bash
set -euo pipefail
INPUT=$(cat)

INCLUDE_PROCESSES=$(echo "$INPUT" | jq -r '.include_processes // true')

HOSTNAME=$(hostname)
OS_VERSION=$(sw_vers -productVersion 2>/dev/null || uname -r)
OS_NAME=$(sw_vers -productName 2>/dev/null || uname -s)

# CPU-Info (macOS)
CPU_BRAND=$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo "unknown")
CPU_CORES=$(sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 0)

# RAM-Info (macOS)
TOTAL_MEM_BYTES=$(sysctl -n hw.memsize 2>/dev/null || echo 0)
TOTAL_MEM_GB=$(echo "scale=1; $TOTAL_MEM_BYTES / 1073741824" | bc 2>/dev/null || echo "0")

# Memory Pressure (macOS)
MEM_PRESSURE=$(memory_pressure 2>/dev/null | grep "System-wide memory free percentage" | awk '{print $NF}' || echo "unknown")

# Disk-Info
DISK_TOTAL=$(df -h / | tail -1 | awk '{print $2}')
DISK_USED=$(df -h / | tail -1 | awk '{print $3}')
DISK_AVAIL=$(df -h / | tail -1 | awk '{print $4}')
DISK_PERCENT=$(df -h / | tail -1 | awk '{print $5}')

# AI-Prozesse
AI_PROCESSES="[]"
if [ "$INCLUDE_PROCESSES" = "true" ]; then
    AI_PROCESSES=$(ps aux | grep -E "(ollama|mlx_lm|mlx-lm)" | grep -v grep | awk '{print $11}' | jq -R -s 'split("\n") | map(select(. != ""))')
fi

jq -n \
    --arg hostname "$HOSTNAME" \
    --arg os "$OS_NAME $OS_VERSION" \
    --arg cpu_brand "$CPU_BRAND" \
    --argjson cpu_cores "$CPU_CORES" \
    --arg total_mem_gb "${TOTAL_MEM_GB}GB" \
    --arg mem_free_pct "$MEM_PRESSURE" \
    --arg disk_total "$DISK_TOTAL" \
    --arg disk_used "$DISK_USED" \
    --arg disk_avail "$DISK_AVAIL" \
    --arg disk_percent "$DISK_PERCENT" \
    --argjson ai_processes "$AI_PROCESSES" \
    '{
        hostname: $hostname,
        os: $os,
        cpu: {brand: $cpu_brand, cores: $cpu_cores},
        memory: {total: $total_mem_gb, free_percent: $mem_free_pct},
        disk: {total: $disk_total, used: $disk_used, available: $disk_avail, used_percent: $disk_percent},
        ai_processes: $ai_processes
    }'
