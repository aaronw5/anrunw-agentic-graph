"""The mechanical part of docs/WRITING_STYLE.md for texts the user reads: which files, says [style] in agraph.toml; the column "in plain words" of the table of agents always belongs to them.
  agraph style [file ...]     findings, one a line; without files: all of them. The loop does it with the other checks; a program with hooks does it when such a file has just been written.
Patterns are hints, not proof: a hit in a quotation or in a technical meaning is fine."""
import glob, os, re
from . import util
WORDS = r"\b(delv\w+|pivotal|crucial\w*|underscor\w+|showcas\w+|testament|tapestry|landscape of|intricate|seamless\w*|leverag\w+|boasts?|bolster\w*|serves? as|stands? as|striking\w*|remarkabl\w+|compelling|punchline|deep dive|shed(?:s|ding)? light|paves? the way|at its core|tells? a story|hidden in plain|under the hood|in a nutshell|game.chang\w+)\b"
PATTERNS = [(r'\bnot (only|just|merely)\b[^.;]{3,80}\bbut\b', 'not only ... but'), (r"\bit(?:'s| is) not (?:just )?[^.;,]{3,50}[,;] (?:it|but)\b", 'not X, but Y'), (r', (highlighting|underscoring|emphasi[sz]ing|reflecting|demonstrating|showcasing|ensuring)\b', '-ing clause that explains the importance'),
            (r'\s—\s.*\s—\s', 'dashes as decoration'), (r'\b(Additionally|Moreover|Furthermore|Notably|Importantly|Interestingly),', 'opening word')]
TITLE = [(r'\?', 'is a question'), (r':\s', 'has a second half after a colon'), (r'^(What|How|Why|When|Where|Does|Do|Is|Are|Can|On|Towards?|Beyond|From|The (path|story|step|road|way|case))\b', 'begins like a headline'),
         (r'(?i)\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|\d+)\b', 'contains a count'), (r'(?i)\b(is|are|was|were|does|do|has|have|fails?|shows?|reveals?|loses?|uses?|follows?|holds?)\b', 'is a sentence'), (r'\.(\s|$)|^(\S+\s+){9,}', 'is long or a sentence')]
FIELDS = ('title', 'question', 'why', 'experiment', 'result', 'conclusion')          # of a study description, docs/EXPERIMENTS.md


def plain(where='text'):
    """[(pattern, plain wording)] of plain_words.tsv; 'repository' has all lines"""
    L = [l.split('\t') for l in util.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'plain_words.tsv')).splitlines() if l.strip() and l[0] != '#']; return [(r, say) for r, say, w in L if where == 'repository' or w == 'text']


def title(t): return [f'title "{t}" {why}' for r, why in TITLE if re.search(r, t)][:2]


def text(p, t):
    P = [(WORDS, 'word')] + ([(r'\b(' + '|'.join(p['style.words']) + r')\b', 'word')] if p['style.words'] else [])
    S = [(r, f'not a word readers know in this sense; {say}') for r, say in plain()]; mild = {why for _, why in P + S}
    return [f'{why}: "...{t[max(0, m.start() - 25):m.end() + 25].strip()}..."'.replace('\n', ' ') for r, why in P + S + PATTERNS for m in re.finditer(r, t, re.I if why in mild else 0)]


def check(p, f):
    t = util.read(f); out = []
    if f == p.file('table'):
        for r in p.table(): out += [f"{r['name']}: {x}" for x in text(p, r['plain'])]
    elif f.endswith('.study.md'):
        for l in t.split('\n'):
            k, _, v = l.partition(':')
            if k == 'title': out += title(v.strip())
            elif k in FIELDS or k in ('held', 'failed', 'note'): out += text(p, v)
    elif f.endswith('.tex'):
        t = re.sub(r'(?<!\\)%.*', '', t)
        for m in re.finditer(r'\\(?:title|section|subsection|subsubsection|paragraph)\*?\{([^{}]+)\}', t): out += title(re.sub(r'\$[^$]*\$|\\\w+', '', m[1]).strip(' .'))
        out += text(p, t)
    elif f.endswith('.html'):
        for m in re.finditer(r'<h[1-3][^>]*>([^<${}]+)</h', t): out += title(m[1].strip())
    else:
        for m in re.finditer(r'^#{1,3} (.+)$', t, re.M): out += title(m[1].strip())
        out += text(p, t)
    return out


def files(p):
    drawn = {p.folder('pages', n, 'index.html') for n in ('agents', 'experiments')}          # made by agraph from texts that are checked themselves
    return [f for f in dict.fromkeys([p.file('table')] + [f for x in p['style.files'] for f in sorted(glob.glob(p.at(x), recursive=True))]) if os.path.isfile(f) and f not in drawn and '/' + p['folders.archive'] + '/' not in f]


def note(p, f):
    f = os.path.realpath(f)
    if f not in files(p): return ''
    o = check(p, f); return f"The user reads this file: {p['style.rules']} applies. " + (f'{len(o)} places to look at: ' + ' | '.join(o[:12]) if o else 'The mechanical check finds nothing; read it once as the user would.')


def look(p): return {p.rel(f): o for f in files(p) for o in [check(p, f)] if o}
