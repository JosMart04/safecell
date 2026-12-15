#!/bin/sh
# Run only in the isolated guest. Supervised mode has no scripted operator.
set -e
mode=$1
ctl() { on -T sc_operator_t ./sc-ctl "$@"; }
readout() { cat /dev/safecell/status; }
record() { on -T sc_recorder_t -p 10 ./sc-recorder "$@"; }
arm() { ctl RESET; ctl START; }
start_acq() {
    on -T sc_acq_t -p 15 ./sc-acq "$1" > acq.log 2>&1 &
    acq=$!
    sleep 0.4
}
check() {
    line=$(readout)
    for field in "$@"; do
        case "$line" in *"$field"*) ;; *) echo "Expected $field in $line"; exit 1;; esac
    done
}
deny() {
    if "$@" > deny.log 2>&1; then echo "Unexpected success"; exit 1; fi
    grep 'Operation not permitted' deny.log
}

# The host exposes this action only on the supervised simulator.
# Replacing a retired producer must not issue RESET or START.
if [ "$mode" = relink ]; then
    case "$2" in ""|*[!0-9]*) exit 2;; esac
    check '"b":"LOCKED"' '"permit":0' '"vision":"WAITING"'
    if [ "$3" = 1 ]; then
        check '"lost":1'
        ctl SESSION "$2"
    fi
    check '"lost":0' '"sample":null' '"session":'"$2"','
    on -T sc_link_t -p 15 ./sc-link "$2" </dev/null > link.log 2>&1 &
    link=$!
    sleep 0.5
    kill -0 "$link"
    exit
fi

# Manual LED bench. One whitelisted operator action per call, issued from the host CLI.
if [ "$mode" = op ]; then
    need() { [ -f "$1.pid" ] || { echo "No $1 running"; exit 3; }; }
    case "$2" in
    link)
        if [ -f link.pid ] && kill -0 "$(cat link.pid)" 2>/dev/null; then echo "Link already running"; exit 3; fi
        on -T sc_link_t -p 15 ./sc-link "$3" </dev/null > link.log 2>&1 &
        echo $! > link.pid
        sleep 0.5
        kill -0 "$(cat link.pid)" || { cat link.log; exit 3; }
        echo "Link started for session $3";;
    session) ctl SESSION "$3";;
    reset) ctl RESET;;
    start) ctl START;;
    estop) ctl ESTOP;;
    release) ctl RELEASE;;
    status) readout;;
    diag) echo "link.pid $(cat link.pid 2>/dev/null)"; tail -n 5 link.log 2>/dev/null
        pidin -F '%a %N' | grep 'sc-' || true;;
    freeze-link)
        need link
        kill -0 "$(cat link.pid)" 2>/dev/null || { echo "Link already exited. See diag"; exit 3; }
        kill -USR1 "$(cat link.pid)"; echo "Link repeats its last IPC sample";;
    stop-link) need link; kill -TERM "$(cat link.pid)" 2>/dev/null || true; rm -f link.pid
        echo "Link stopped";;
    stop-supervisor) need supervisor; kill -TERM "$(cat supervisor.pid)" 2>/dev/null || true
        rm -f supervisor.pid; echo "Supervisor stopped";;
    *) echo "Unknown action"; exit 2;;
    esac
    exit
fi

on -T sc_netcam_t ./sc-probe idle
if [ "$mode" = test ]; then
    on -T sc_acq_t ./sc-probe name
    ./sc-probe name
    echo "PASS N1 registration"
fi
limit=100
guard=
if [ "$mode" = supervised ]; then guard=--supervised; fi
if [ "$mode" = board ] || [ "$mode" = bench ] || [ "$mode" = supervised ]; then limit=300; fi
on -T sc_supervisor_t -p 20 ./sc-supervisor -S "$limit" $guard > supervisor.log 2>&1 &
supervisor=$!
sleep 0.6
grep 'sc_supervisor_t -> sc_supervisor_t__run' supervisor.log >&2 || { cat supervisor.log >&2; exit 1; }
on -T sc_statusfs_t -p 10 ./sc-statusfs > status.log 2>&1 &
observer=$!
on -T sc_heartbeat_t -p 15 ./sc-heartbeat > heartbeat.log 2>&1 &
heartbeat=$!
sleep 0.4
check '"reason":"BOOT"' '"permit":0'

if [ "$mode" = supervised ]; then
    if ./sc-ctl status > /dev/null 2>&1; then exit 1; fi
    if on -T sc_guard_t ./sc-ctl status > /dev/null 2>&1; then exit 1; fi
    check '"vision":"WAITING"'
    on -T sc_link_t -p 15 ./sc-link 1 </dev/null > link.log 2>&1 &
    record --follow
    exit
fi

if [ "$mode" = board ]; then
    if ./sc-ctl status > /dev/null 2>&1; then exit 1; fi
    (
        session=1
        while :; do
            for fault in repeat silence; do
                if [ "$session" -gt 1 ]; then ctl SESSION "$session"; fi
                on -T sc_link_t -p 15 ./sc-link "$session" </dev/null > link.log 2>&1 &
                link=$!
                sleep 0.7
                ctl RESET
                sleep 0.45
                ctl START
                sleep 4
                if [ "$fault" = repeat ]; then
                    kill -USR1 "$link" || true
                else
                    kill -STOP "$link" "$heartbeat" || true
                fi
                sleep 2
                kill -TERM "$link" || true
                if [ "$fault" = silence ]; then kill -CONT "$link" "$heartbeat" || true; fi
                wait "$link" || true
                sleep 0.3
                session=$((session + 1))
            done
        done
    ) > demo.log 2>&1 &
    record --follow
    exit
fi

if [ "$mode" = bench ]; then
    # Physical LED bench: nothing is armed automatically. See docs/esp32-bench.md.
    if ./sc-ctl status > /dev/null 2>&1; then exit 1; fi
    rm -f link.pid
    echo "$supervisor" > supervisor.pid
    record --follow
    exit
fi

if [ "$mode" = serve ]; then
    # Refuse a learning image even if the startup type looks correct.
    if ./sc-ctl status > /dev/null 2>&1; then exit 1; fi
    start_acq 1
    (
        while :; do
            arm
            sleep 4
            kill -USR1 "$acq"
            sleep 2.4
            kill -USR2 "$acq"
            sleep 0.6
            ctl RESET
            sleep 0.7
            ctl START
            sleep 4
            kill -STOP "$acq" "$heartbeat"
            sleep 2
            kill -CONT "$acq" "$heartbeat"
            sleep 1
        done
    ) > /dev/null 2>&1 &
    record --follow
    exit
fi

echo "PASS S0 locked at boot"
./sc-probe deadlines
on -T sc_operator_t ./sc-probe contract
on -T sc_acq_t -p 15 ./sc-probe samples > sample.log 2>&1 &
probe=$!
sleep 0.4
ready=$(ctl RESET)
case "$ready" in *'"b":"READY"'*) ;; *) echo "S1 reset failed $ready"; cat sample.log; exit 1;; esac
# Check the correlated reply. The producer injects its fault immediately
# after receiving its first renewal, before a separate reader may run.
running=$(ctl START)
case "$running" in *'"b":"RUNNING"'*'"permit":1'*) ;; *) echo "S1 start failed $running"; cat sample.log; exit 1;; esac
echo "PASS S1 explicit start"
wait "$probe" || { cat sample.log; exit 1; }
cat sample.log
sleep 0.2
check '"reason":"SOURCE_LOST"' '"first":"STALE"'
ctl SESSION 2 > /dev/null
start_acq 2
arm > /dev/null
kill -STOP "$acq"
sleep 0.4
check '"b":"LOCKED"' '"a":"RUNNING"' '"reason":"STALE"' '"permit":0'
kill -CONT "$acq"
sleep 0.2
ctl START > /dev/null
check '"b":"LOCKED"'
echo "PASS S2 heartbeat survives frozen acquisition, restart refused"
arm > /dev/null
kill -USR1 "$acq"
sleep 0.4
check '"a":"RUNNING"' '"reason":"STALE"'
kill -USR2 "$acq"
sleep 0.3
arm > /dev/null
check '"b":"RUNNING"'
echo "PASS S3 duplicate stream and manual recovery"
./sc-probe readers
pidin -f an_ | grep 'sc-'
pidin -F "%a %b %N %p %J" | grep 'sc-'
if [ "$mode" = test ]; then
    on -T sc_trace_t tracelogger -s 3 -f /dev/shmem/sc.kev > trace.log 2>&1 &
else
    tracelogger -s 3 -f /dev/shmem/sc.kev > trace.log 2>&1 &
fi
trace=$!
sleep 1
kill -STOP "$acq" "$heartbeat"
./sc-probe mark
wait "$trace" || { cat trace.log; exit 1; }
check '"b":"LOCKED"' '"a":"LOCKED"' '"reason":"STALE"'
echo "PASS S4 silence"
kill -CONT "$acq" "$heartbeat"
sleep 0.3
arm > /dev/null
kill -KILL "$acq"
sleep 0.3
check '"reason":"SOURCE_LOST"' '"first":"SOURCE_LOST"'
if on -T sc_acq_t ./sc-acq 2; then exit 1; fi
ctl SESSION 3 > /dev/null
start_acq 3
check '"reason":"SESSION"' '"permit":0'
arm > /dev/null
check '"b":"RUNNING"'
echo "PASS S5 disconnect, old session refused, fresh session recovered"
on -T sc_recorder_t -p 10 ./sc-recorder --follow > /dev/null &
reader=$!
sleep 0.3
kill -STOP "$reader" "$observer"
sleep 0.4
ctl status | grep '"b":"RUNNING"' > /dev/null
kill -CONT "$observer" "$reader"
kill -TERM "$reader"
sleep 0.3
check '"b":"RUNNING"'
echo "PASS S6 stalled observers isolated"
ctl ESTOP > /dev/null
ctl RESET > /dev/null
check '"stop":1' '"reason":"ESTOP"'
ctl RELEASE > /dev/null
check '"stop":0' '"b":"LOCKED"'
arm > /dev/null
check '"b":"RUNNING"'
echo "PASS S7 separate release, reset and start"

if [ "$mode" = test ]; then
    check '"denied":0'
    deny ./sc-ctl status
    deny on -T sc_netcam_t ./sc-ctl status
    check '"denied":0'
    echo "PASS N2 N3 connection policy"
    on -T sc_acq_t ./sc-probe denied
    deny on -T sc_heartbeat_t ./sc-acq 3
    check '"denied":2' '"b":"RUNNING"'
    echo "PASS N4 N5 supervisor permission checks"
    on -T sc_netcam_t ./sc-probe serial
    echo "PASS N6 virtual UART isolation"
fi
record > events.jsonl
kill -STOP "$supervisor"
sleep 0.2
check '"supervisor":"UNRESPONSIVE"' '"permit":"UNKNOWN"'
kill -KILL "$supervisor"
sleep 0.3
check '"supervisor":"UNRESPONSIVE"'
if ctl status; then exit 1; fi
echo "PASS S8 supervisor frozen and terminated"
