import socket
import time


def measure_latency(host="8.8.8.8", port=53, count=3, timeout=2):
    # we don't use a real ping because ICMP needs admin rights on most
    # computers. a TCP connect works for anyone. 8.8.8.8 port 53 is google's
    # DNS so it's basically always up
    try:
        if count < 1:
            return None

        times = []
        for _ in range(count):
            start = time.perf_counter()
            try:
                # timeout is important, otherwise a dead server can freeze the whole program
                conn = socket.create_connection((host, port), timeout=timeout)
            except OSError:
                # refused, no internet, timed out etc. just skip this one so a
                # single bad try doesn't mess up the average
                continue

            # stop the timer right after connecting, closing the socket isn't
            # part of the trip over the network
            ms = (time.perf_counter() - start) * 1000
            conn.close()
            times.append(ms)

        # every try failed
        if not times:
            return None

        return round(sum(times) / len(times), 1)

    except Exception:
        # bad arguments or something weird we didn't expect. the main program
        # shouldn't crash because of this file so we just return None
        return None
