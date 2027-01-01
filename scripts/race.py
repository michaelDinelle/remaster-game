"""Which version is quicker? Starts them in turns, and stops its own clock when a line appears, so a game with a wrong clock cannot flatter itself.
Usage: race.py 'first picture' 7 'OLD COMMAND' 'NEW COMMAND' [MORE]   the line is a regular expression, 7 the number of rounds
Have the game print a line when its first picture is on the screen, and run it unseen and silent."""

import re, shlex, signal, statistics, subprocess, sys, threading, time


def one(command, line, most=60):
    at = time.perf_counter()
    p = subprocess.Popen(shlex.split(command), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
    watchdog = threading.Timer(most, p.kill)
    watchdog.start()
    took = next((time.perf_counter() - at for s in p.stdout if re.search(line, s)), None)
    watchdog.cancel()
    p.send_signal(signal.SIGKILL)
    p.wait()
    return took


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    line, rounds, commands = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    took = [[] for _ in commands]
    for n in range(rounds + 1):
        for k in sorted(range(len(commands)), reverse=n % 2):  # nobody always goes first
            t = one(commands[k], line)
            if t is None:
                sys.exit(f'{line!r} never came: {commands[k]}')
            if n:  # the first round only wakes the disk
                took[k].append(t)
    for c, t in zip(commands, took):
        print(f'{statistics.median(t):7.3f} s  ({min(t):.3f} to {max(t):.3f})  {statistics.median(t) / statistics.median(took[0]) * 100:4.0f} %  {c}')
