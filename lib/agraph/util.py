"""Small helpers used everywhere: time stamps, files replaced in one step, shell commands with a time limit."""
import contextlib, fcntl, json, os, subprocess, time


def utc(t=None): return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t))


def stamp(t=None): return time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(t))


def seconds(text):
    """'2030-01-31T12:00:00.000Z' -> seconds since 1970"""
    import calendar
    return calendar.timegm(time.strptime(text[:19], '%Y-%m-%dT%H:%M:%S'))


def elapsed(s):
    """[[dd-]hh:]mm:ss of ps -> seconds"""
    d, s = s.split('-') if '-' in s else (0, s); n = [int(x) for x in s.split(':')]; n = [0] * (3 - len(n)) + n
    return int(d) * 86400 + n[0] * 3600 + n[1] * 60 + n[2]


def hm(sec): return '-' if sec is None else f'{int(sec // 3600)}h{int(sec % 3600 // 60):02d}'


def read(f, default=''):
    try:
        with open(f, errors='replace') as h: return h.read()
    except OSError: return default


def load(f, default):
    try:
        with open(f) as h: return json.load(h)
    except (OSError, ValueError): return default


def write(f, text):
    """Replaces a file in one step. The process number is part of the temporary name: two runs at the same moment do not take each other's file."""
    os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True); t = f'{f}.{os.getpid()}.tmp'
    with open(t, 'w') as h: h.write(text)
    os.replace(t, f)


def save(f, data): write(f, json.dumps(data, indent=0, sort_keys=True))


def append(f, text):
    os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True)
    with open(f, 'a') as h: h.write(text)


@contextlib.contextmanager
def lock(f):
    """One process at a time"""
    os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True)
    with open(f, 'a') as h: fcntl.flock(h, fcntl.LOCK_EX); yield


def sh(cmd, timeout=60, data=None, cwd=None, env=None):
    """(return code, output, output with errors); a command that takes too long or does not exist gives code 124 or 127"""
    try:
        r = subprocess.run(cmd, shell=isinstance(cmd, str), input=data, capture_output=True, text=True, errors='replace', timeout=timeout, cwd=cwd, env=env)
        return r.returncode, r.stdout, r.stdout + r.stderr
    except subprocess.TimeoutExpired: return 124, '', 'took too long'
    except OSError as e: return 127, '', str(e)


def alive(pid):
    try: os.kill(int(pid), 0); return True
    except PermissionError: return True
    except (OSError, ValueError, TypeError): return False


def age(f, now=None):
    """seconds since the file was written, None without a file"""
    try: return max(0, (now or time.time()) - os.path.getmtime(f))
    except OSError: return None
