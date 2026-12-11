#!/usr/bin/env bash
for p in $(pgrep -f "^node .*agentcore dev"); do kill $p 2>/dev/null; done
sleep 4
setsid nohup "$(dirname "$0")/scripts_dev.sh" > /tmp/acdev.log 2>&1 < /dev/null &
for i in $(seq 1 40); do grep -q "Application startup complete" /tmp/acdev.log && break; sleep 1; done
grep -iE "error|Traceback|startup complete" /tmp/acdev.log | tail -3
