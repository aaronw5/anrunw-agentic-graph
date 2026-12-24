#!/usr/bin/env python3
"""A picture of a web page on this machine, taken with Chrome or Chromium: python3 tools/page_picture.py <file or address>[#place] <picture.png> [--width 1240] [--height 1400] [--dark] [--seconds 6]
A width below 500 is shown inside a frame of that width, because Chrome opens no smaller window. Prints the errors of the page; exit code 1 if there were some or no picture was made.
$CHROME names the program if it is not found."""
import argparse, os, re, shutil, subprocess, sys, tempfile
P = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium', 'google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser']


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('page'); a.add_argument('picture'); a.add_argument('--width', type=int, default=1240); a.add_argument('--height', type=int, default=1400); a.add_argument('--dark', action='store_true'); a.add_argument('--seconds', type=float, default=6); a = a.parse_args()
    chrome = os.environ.get('CHROME') or next((x for x in map(shutil.which, P) if x), None)
    if not chrome: sys.exit('no Chrome or Chromium found; name it in $CHROME')
    f, _, place = a.page.partition('#'); url = a.page
    if not re.match(r'[a-z]+://', f):
        if not os.path.isfile(f): sys.exit(f'{f} is not there')
        url = 'file://' + os.path.abspath(f) + ('#' + place if place else '')
    out = os.path.abspath(a.picture); old = os.path.getmtime(out) if os.path.exists(out) else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        w = a.width
        if w < 500:
            with open(os.path.join(d, 'frame.html'), 'w') as h: h.write(f'<body style="margin:0"><iframe src="{url.replace(chr(34), "%22")}" style="border:0;width:{w}px;height:{a.height}px"></iframe>')
            url = 'file://' + os.path.join(d, 'frame.html'); w = 500
        r = subprocess.run([chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', f'--user-data-dir={d}/profile', f'--blink-settings=preferredColorScheme={0 if a.dark else 1}', '--force-device-scale-factor=2', f'--window-size={w},{a.height}',
                            f'--virtual-time-budget={round(a.seconds * 1000)}', '--enable-logging=stderr', '--v=0', f'--screenshot={out}', url], capture_output=True, text=True, timeout=180)
    E = [m[1] for m in re.finditer(r'CONSOLE[^\]]*\] (".*(?:Error|error|Uncaught).*)', r.stderr)]; print(*['error of the page: ' + e[:300] for e in E], sep='\n', end='\n' if E else '')
    made = os.path.exists(out) and os.path.getmtime(out) != old; print(a.picture if made else 'no picture was made: ' + r.stderr[-300:]); return int(bool(E) or not made)


if __name__ == '__main__': sys.exit(main())
