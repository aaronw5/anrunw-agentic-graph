"""python3 -m unittest tests/test_drafts.py     The page of a draft, changes saved on it, and Overleaf. A local bare repository takes the place of Overleaf, and a small script that of LaTeX;
one class uses tectonic if it is installed, without network."""
import http.client, json, os, random, re, shutil, subprocess, sys, tempfile, threading, time, unittest
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path[:0] = [os.path.join(R, 'tests'), os.path.join(R, 'example'), os.path.join(R, 'lib')]
import nothing_real
import project as E
from agraph import alerts, clean, draft, edits, latex, loop, overleaf, serve, util, web
from agraph.config import Project
HAVE = all(shutil.which(x) for x in ('pdftotext', 'pdftoppm', 'pdfinfo')); RES, HEIGHTS = 'sections/results.tex', 'tables/heights.tex'
L1, L2, L3 = 'Loaves without rest are', 'The first hour adds', 'No loaf shrinks within three hours.'


def git(d, *a): return subprocess.run(['git', '-C', d, '-c', 'user.name=Somebody', '-c', 'user.email=somebody@example.org', *a], capture_output=True, text=True, check=True).stdout


@unittest.skipUnless(HAVE, 'poppler (pdftotext, pdftoppm, pdfinfo) is not installed')
class Base(unittest.TestCase):
    more = ''
    @classmethod
    def setUpClass(c):          # the project is built once; each test gets a copy
        c.tmp = tempfile.TemporaryDirectory(prefix='agraph_test_', ignore_cleanup_errors=True); c.addClassCleanup(c.tmp.cleanup); x = E.build(os.path.join(c.tmp.name, 'first', 'bread'), 'none'); x.paper(); shutil.copyfile(os.path.join(R, 'tests', 'replacement_latex.py'), os.path.join(c.tmp.name, 'latex.py'))
        x.write('agraph.toml', x.read('agraph.toml').replace('[context]\n', f'[latex]\ncommand = "{sys.executable} {c.tmp.name}/latex.py"\n\n[draft]\nquiet_minutes = 0\n\n[context]\n', 1).replace('draft = "p1/main.pdf"', 'draft = "p1/main.pdf"\noverleaf = "@@"', 1)); c.first = x
    def setUp(self):
        self.d = tempfile.mkdtemp(dir=self.tmp.name); shutil.copytree(self.first.root, self.d + '/bread', symlinks=True); self.x = E.Example(self.d + '/bread'); self.set('@@', self.d + '/over.git'); self.said = []; self.n = 1000
    def set(self, a, b): t = self.x.read('agraph.toml'); self.assertIn(a, t); self.x.write('agraph.toml', t.replace(a, b, 1)); self.p = Project(self.x.root); self.s = latex.papers(self.p)[0]
    def read(self, f=RES): return self.x.read('p1/' + f)
    def change(self, a, b, f=RES): t = self.read(f); self.assertIn(a, t); self.x.write('p1/' + f, t.replace(a, b, 1))
    # ---- somebody who works on Overleaf
    def begin(self, F=None):
        self.over = self.d + '/person'; subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', self.d + '/over.git'], check=True); git(self.d, 'clone', '-q', self.d + '/over.git', self.over)
        for f, t in (F or {'main.tex': '\\documentclass{article}\n\\title{x}\n\\begin{document}\n\\maketitle\n\\section{Introduction}\n\\end{document}\n'}).items(): self.wr(f, t)
        self.send()
    def wr(self, f, t): f = os.path.join(self.over, f); os.makedirs(os.path.dirname(f), exist_ok=True); util.write(f, t)
    def there(self, f=RES): git(self.over, 'pull', '-q', 'origin', 'main'); return util.read(os.path.join(self.over, f))
    def send(self): git(self.over, 'add', '-A'); git(self.over, 'commit', '-qm', 'x'); git(self.over, 'push', '-q', 'origin', 'HEAD:main')
    def person(self, a, b, f=RES): t = self.there(f); self.assertIn(a, t); self.wr(f, t.replace(a, b, 1)); self.send()
    def round(self, rc=0, **k): c, t = overleaf.sync(self.s, self.said.append, **k); self.assertEqual(c, rc, t); return t
    def joined(self): self.begin(); t = self.round(what='join'); self.assertIn('joined', t); return t


class Page(Base):
    def info(self): return json.loads(self.x.read('pages/draft-p1/data/info.json'))
    def test_page_of_the_draft(self):
        self.assertEqual(draft.draw(self.p), {'p1': None}); i = self.info(); D = i['drafts'][0]; self.assertEqual([f['path'] for f in D['files']], ['main.tex', 'sections/method.tex', RES, HEIGHTS, 'refs.bib']); self.assertEqual([h[0] for h in D['heads']][:4], ['Abstract', '1. Introduction', '2. Method', '2.1. Baking'])
        self.assertTrue(D['pics'] and all(os.path.exists(self.x.root + '/pages/draft-p1/' + f) for f in [*D['pics'], D['pdf']])); self.assertTrue(os.path.exists(self.x.root + '/p1/main.pdf')); self.assertEqual((D['why'], D['newer'], D['heads'][5][4]), ('', [], 1))
        h = self.x.read('pages/draft-p1/index.html'); self.assertNotRegex(h, '__[A-Z]+__'); self.assertIn('Loaves without rest', h); self.assertIn('draft-p1', web.pages(self.p)); self.assertNotIn('draft-p2', web.pages(self.p)); self.assertEqual(draft.alerts(self.p), {})
    def test_only_what_changed_is_new(self):
        draft.draw(self.p); web.uploaded(self.p, ['draft-p1', 'v1']); self.change(L1, 'Loaves with no rest are'); draft.draw(self.p); F = [os.path.basename(f) for f in util.load(web.state(self.p, 'draft-p1'), {})['files']]
        self.assertIn('d0-sections-results-tex.json', F); self.assertNotIn('d0-main-tex.json', F); self.assertNotIn('index.html', F); self.assertIn('d0-paper.pdf', F)
    def test_source_that_does_not_compile(self):
        draft.draw(self.p); was = self.info()['drafts'][0]; self.change(L1, '\\nosuchcommand ' + L1); draft.draw(self.p); D = self.info()['drafts'][0]; self.assertEqual(D['sum'], was['sum']); self.assertIn('results.tex, line 4', D['why']); self.assertEqual(D['newer'], [RES])
        self.assertIn('DRAFT P1', loop.collect(self.p)); self.change('\\nosuchcommand ', ''); draft.draw(self.p); self.assertNotIn('DRAFT P1', loop.collect(self.p)); self.assertEqual(self.info()['drafts'][0]['why'], '')
    def test_writer_is_not_disturbed(self):
        draft.draw(self.p); was = self.info()['drafts'][0]['sum']; self.set('quiet_minutes = 0', 'quiet_minutes = 10'); self.change(L1, 'Loaves with no rest are'); draft.draw(self.p); D = self.info()['drafts'][0]; self.assertEqual((D['sum'], D['newer']), (was, [RES])); draft.draw(self.p, again=True); self.assertNotEqual(self.info()['drafts'][0]['sum'], was)
    def test_personal_data(self):
        home = os.path.expanduser('~') + '/x.md'; self.change(L3, L3 + f' % src: {home}'); draft.draw(self.p); t = self.x.read('pages/draft-p1/data/file/d0-sections-results-tex.json'); self.assertNotIn(home, t); self.assertIn(L3 + ' % src: a local folder', t)
        self.change(L3, L3 + ' Write to someone@example.org.'); draft.draw(self.p); self.assertNotIn('someone@', ''.join(util.read(os.path.join(d, f)) for d, _, F in os.walk(self.x.root + '/pages/draft-p1') for f in F if not f.endswith(('.png', '.pdf')))); self.assertIn('PRIVATE P1 ' + RES, draft.alerts(self.p)); self.assertEqual(self.info()['drafts'][0]['files'][2]['no'], 1)
        self.set('[draft]\n', '[private]\nallowed = ["someone@example.org"]\n\n[draft]\n'); draft.draw(self.p, again=True); self.assertIn('someone@', self.x.read('pages/draft-p1/data/file/d0-sections-results-tex.json')); self.assertEqual(draft.alerts(self.p), {})
    def test_names_count_as_whole_words(self):
        self.set('[draft]\n', '[private]\nwords = ["Max"]\n\n[draft]\n'); self.assertEqual(clean.paper(self.p, 'the maximum height'), []); self.assertEqual(clean.paper(self.p, 'thanks to Max.'), ['Max'])
    def test_earlier_draft_and_no_latex(self):
        shutil.copytree(self.x.root + '/p1', self.x.root + '/p1/draft1'); self.set('draft = "p1/main.pdf"', 'earlier = ["p1/draft1/main.pdf"]\ndraft = "p1/main.pdf"'); draft.draw(self.p); self.assertEqual([d['id'] for d in self.info()['drafts']], ['d0', 'd1'])
        self.set('command = "' + sys.executable, 'command = "no-such-program'); self.assertIn('no LaTeX program', latex.cannot(self.p)); self.change(L1, 'Loaves with no rest are'); draft.draw(self.p); i = self.info(); self.assertIn('no LaTeX program', i['edit']['cannot']); self.assertTrue(i['drafts'][0]['pics'])
        self.assertEqual(self.info()['drafts'][0]['heads'][5][4], 1)          # the page of a heading is then found by its words
    def test_needed_files(self):
        r = self.x.root + '/p1/'; self.x.write('p1/figs/a.png', 'x'); self.x.write('p1/own.sty', '%'); self.x.write('p1/data/b.csv', '1'); self.change(L3, L3 + '\n\\includegraphics[width=1cm]{a}\n%\\includegraphics{no}'); self.change('\\begin{document}', '\\graphicspath{{figs/}}\n\\begin{document}', 'main.tex'); self.set('[draft]\n', 'more = ["data/*.csv"]\n\n[draft]\n')
        self.assertEqual(set(self.s.needed()) - set(self.s.files()), {'figs/a.png', 'own.sty', 'data/b.csv'})
    def test_moved_lines(self): self.assertEqual(latex.moved('a\nb\nc', 'a\nx\nb\nc'), [[1, 1], [2, 3]]); self.assertEqual(latex.moved('a', 'a'), []); self.assertEqual(latex.words(r'Results on \emph{loaves} and $h_T$\label{s:x}'), 'Results on loaves and h_T')


class Edits(Base):
    def shown(self, f=RES): return latex.shown(self.p, f, self.read(f))[0]
    def save(self, f, text, base=None, after=(), **q):
        self.n += 1; edits.take_in(self.s, 'd0-' + re.sub('[^A-Za-z0-9]+', '-', f), dict(path=f, base=self.shown(f) if base is None else base, text=text, at=self.n, after=list(after), **q)); return self.n
    def go(self): edits.turn(self.p, self.said.append); return {e['at']: e for e in edits.saves(self.s)}
    def test_change_goes_into_the_paper_and_on(self):
        self.joined(); x = self.read(); a = self.save(RES, self.shown().replace(L1, 'From the page. ' + L1)); s = self.go(); self.assertEqual(s[a]['state'], 'sent'); self.assertEqual(self.read(), x.replace(L1, 'From the page. ' + L1)); self.assertIn('From the page.', self.there()); self.assertNotIn('% src', self.there())
        draft.draw(self.p); self.assertEqual(json.loads(self.x.read('pages/draft-p1/data/info.json'))['edits']['d0-sections-results-tex']['state'], 'sent')
    def test_without_overleaf(self): a = self.save(RES, self.shown().replace(L1, 'Now ' + L1)); self.assertEqual(self.go()[a]['state'], 'taken'); self.assertIn('Now ' + L1, self.read()); self.assertTrue(any(f == 'results.tex' for _, _, F in os.walk(self.p.q('draft', 'p1', 'before')) for f in F))
    def test_other_places_changed_meanwhile(self):
        self.joined(); b = self.shown(); self.change(L3, 'Here: ' + L3); self.person('{Results}', '{There: Results}'); a = self.save(RES, b.replace(L2, 'Page: ' + L2), b); s = self.go(); self.assertEqual(s[a]['state'], 'sent', s[a].get('why'))
        for w in ('Here: ', 'There: ', 'Page: '): self.assertIn(w, self.read()); self.assertIn(w, self.there())
    def test_change_that_does_not_compile(self):
        x = self.read(); b = self.shown(); t = b.replace(L2, '\\nosuchcommand ' + L2); a = self.save(RES, t, b); s = self.go(); self.assertEqual(s[a]['state'], 'error'); self.assertIn('results.tex, line 4', s[a]['why']); self.assertEqual(self.read(), x)
        a = self.save(RES, t.replace('\\nosuchcommand ', 'Right: '), b, [a]); self.assertEqual(self.go()[a]['state'], 'taken'); self.assertIn('Right: ', self.read())
    def test_one_bad_file_does_not_stop_the_other(self):
        a = self.save(RES, self.shown().replace(L1, 'One. ' + L1)); a2 = self.save(RES, self.shown().replace(L1, 'Two. ' + L1), after=[a]); b = self.save(HEIGHTS, self.shown(HEIGHTS).replace('0 & 6.0', '\\nosuchcommand & 6.0')); s = self.go()
        self.assertEqual([s[i]['state'] for i in (a, a2, b)], ['replaced', 'taken', 'error']); self.assertIn('Two. ', self.read()); self.assertNotIn('nosuch', self.read(HEIGHTS))
    def test_conflict_is_decided_by_the_user(self):
        b = self.shown(); self.change(L3, 'Form from here.'); x = self.read(); t = b.replace(L3, 'Form of the user.'); a = self.save(RES, t, b); s = self.go(); self.assertEqual(s[a]['state'], 'conflict'); self.assertIn('Form from here.', s[a]['here'][0]); self.assertEqual(self.read(), x); self.assertIn('EDIT P1', loop.collect(self.p))
        self.change('Form from here.', 'Newer form from here.'); a2 = self.save(RES, t, b, [a], mine=a); s = self.go(); self.assertEqual(s[a2]['state'], 'conflict'); self.assertIn('Newer', self.read()); a3 = self.save(RES, t, b, [a, a2], mine=a2); self.assertEqual(self.go()[a3]['state'], 'taken'); self.assertIn('Form of the user.', self.read()); self.assertNotIn('Newer', self.read())
    def test_same_line_on_overleaf(self):
        self.joined(); self.person(L3, 'Form on Overleaf.'); a = self.save(RES, self.shown().replace(L3, 'Form on the page.')); s = self.go(); self.assertEqual(s[a]['state'], 'taken'); self.assertIn('Overleaf', s[a]['why']); self.assertIn('Form on Overleaf.', self.there()); self.assertIn('Form on the page.', self.read()); self.assertIn('OVERLEAF P1', loop.collect(self.p))
    def test_refused_saves(self):
        a = self.save(RES, self.shown() + ' /Users' + '/someone/x'); b = self.save('../x.tex', 'a', 'b'); c = self.save('AGENTS.md', 'a', 'b'); s = self.go(); self.assertEqual([s[i]['state'] for i in (a, b, c)], ['error'] * 3); self.assertFalse(os.path.exists(self.x.root + '/x.tex'))
        self.assertEqual(edits.take_in(self.s, '../../x', dict(path=RES, base='', text='', at=1)), 0); self.assertEqual(edits.take_in(self.s, 'd0-x', dict(path=RES, base='', text='', at='1')), 0)
    def test_two_windows_and_taking_back(self):
        b = self.shown(); self.n += 1; o = dict(path=RES, base=b, text=b.replace(L1, 'Other window. ' + L1), at=self.n, after=[]); a = self.save(RES, b.replace(L3, 'This window. ' + L3), b, also=[o]); self.assertEqual(self.go()[a]['state'], 'taken'); self.assertIn('Other window.', self.read()); self.assertIn('This window.', self.read())
        x = self.read(); a = self.save(RES, self.shown().replace(L1, 'Away. ' + L1)); self.assertTrue(edits.drop(self.s, 'd0-sections-results-tex', a)); self.assertEqual(self.go()[a]['state'], 'dropped'); self.assertEqual(self.read(), x); self.assertFalse(edits.drop(self.s, 'd0-sections-results-tex', a - 1))
    def test_taking_back_what_was_read_already(self):
        x = self.read(); b = self.shown(); a = self.save(RES, b.replace(L1, 'Away. ' + L1), b); self.go(); self.assertIn('Away. ', self.read()); self.change(L3, L3 + ' Meanwhile.'); r = self.save(RES, b, b, [a], back=1); self.assertEqual(self.go()[r]['state'], 'taken'); self.assertEqual(self.read(), x.replace(L3, L3 + ' Meanwhile.'))
        b = self.shown(); a = self.save(RES, b.replace(L1, 'Away. ' + L1), b); r = self.save(RES, b, b, [a], back=1); s = self.go(); self.assertEqual([s[a]['state'], s[r]['state']], ['replaced', 'taken']); self.assertNotIn('Away. ', self.read()); r = self.save(RES, b, b, [a + 50], back=1); self.assertEqual(self.go()[r]['state'], 'taken'); self.assertEqual(self.shown(), b)
    def test_answer_of_a_database(self):
        self.set('[context]\n', '[context]\n'); d = dict(id='d0-sections-results-tex', data=dict(path=RES, base=self.shown(), text=self.shown().replace(L1, 'Web. ' + L1), at=5, after=[])); f = self.d + '/answer'; util.write(f, json.dumps(dict(docs=[d]))); self.assertIn('1 new', self.x.agraph('edits', 'in', 'P1', f, ok=0)); util.write(f, json.dumps(d) + '\n'); self.assertIn('0 new', self.x.agraph('edits', 'in', 'P1', f, ok=0)); self.go(); self.assertIn('Web. ', self.read())
        self.assertEqual(edits.due(self.p), []); self.set('quiet_minutes = 0', 'quiet_minutes = 0\nweb_edits_minutes = 30'); self.assertEqual(edits.due(self.p), []); os.utime(edits.folder(self.s, 'looked'), (1, 1)); self.assertEqual(len(edits.due(self.p)), 1); self.assertIn('UNREAD P1', edits.alerts(self.p)); self.assertIn('agraph edits in P1', self.x.agraph('wait', 'page', ok=0))


class Server(Base):
    def ask(self, method, path, body=None, **h):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10); own = {'Host': f'127.0.0.1:{self.port}', 'Origin': f'http://127.0.0.1:{self.port}', 'Content-Type': 'application/json'}; c.request(method, path, None if body is None else json.dumps(body), {**own, **{k.replace('_', '-'): v for k, v in h.items()}}); r = c.getresponse(); t = r.read(); c.close(); return r.status, t
    def test_saving_through_the_local_server(self):
        draft.draw(self.p); h = serve.server(self.p, 0); self.port = h.server_port; threading.Thread(target=h.serve_forever, daemon=True).start(); self.addCleanup(h.server_close); self.addCleanup(h.shutdown); t = latex.shown(self.p, RES, self.read())[0]; d = dict(id='d0-sections-results-tex', data=dict(path=RES, base=t, text=t.replace(L1, 'Saved. ' + L1), at=7, after=[]))
        self.assertEqual(h.server_address[0], '127.0.0.1'); self.assertEqual(self.ask('GET', '/draft-p1/index.html')[0], 200); self.assertEqual(self.ask('GET', '/../agraph.toml')[0], 404)
        for bad in (dict(Origin='http://other.example.org'), dict(Host='other.example.org'), dict(Content_Type='text/plain'), dict(Origin='')): self.assertEqual(self.ask('POST', '/draft-p1/edits', d, **bad)[0], 403, bad)
        self.assertEqual(self.ask('GET', '/draft-p1/edits', Host='other.example.org')[0], 403); self.assertEqual(self.ask('POST', '/draft-p9/edits', d)[0], 404); self.assertEqual(edits.saves(self.s), [])
        self.assertEqual(self.ask('POST', '/draft-p1/edits', d)[0], 200); self.assertEqual(json.loads(self.ask('GET', '/draft-p1/edits')[1])['edits']['d0-sections-results-tex']['at'], 7); self.assertTrue(os.path.exists(self.p.q('edits', 'new'))); edits.turn(self.p); self.assertIn('Saved. ', self.read()); self.assertEqual(self.ask('POST', '/draft-p1/edits', dict(id=d['id'], drop=7))[0], 409)


class Overleaf(Base):
    def test_first_time(self):
        before = self.s.ours(); self.joined(); self.assertEqual(self.s.ours(), before); self.assertNotIn('% src', self.there('main.tex') + self.there()); self.assertIn('% An invented paper', self.there('main.tex')); self.assertEqual(self.round(), 'no change'); self.assertIn('already', self.round(what='join')); self.assertEqual(git(self.over, 'log', '-1', '--format=%an <%ae> %s').strip(), 'agraph <agraph@example.org> Changes from the project folder')
    def test_both_directions(self):
        self.joined(); x = self.read(); self.person(L1, 'Added there. ' + L1)
        t = self.there(); self.wr(RES, t.replace('\\section{Results}', '\\section{Results}\n\\input{extra}\n% remark of somebody')); self.wr('extra.tex', 'New file.\n'); self.send(); self.change(L3, 'Added here. ' + L3); self.round(); r = self.read(); w = self.there()
        for y in ('Added there. ', '% remark of somebody', 'Added here. ', '\\input{extra}'): self.assertIn(y, r); self.assertIn(y, w)
        self.assertEqual([l for l in r.split('\n') if '% src' in l], [l for l in x.split('\n') if '% src' in l]); self.assertNotIn('% src', w); self.assertIn('New file.', self.read('extra.tex')); self.assertEqual(self.round(), 'no change')
        self.change('\\input{extra}\n', ''); self.assertIn('extra.tex', self.round()); self.assertEqual(self.there('extra.tex'), ''); self.assertEqual(self.read('extra.tex'), 'New file.\n')          # no longer used: taken out there, kept here
    def test_conflict(self):
        self.joined(); self.person(L3, 'Changed there.'); self.change(L3, 'Changed here.'); z = self.read(); head = git(self.d + '/over.git', 'rev-parse', 'main'); self.assertIn('CONFLICT', self.round(1)); self.assertEqual((self.read(), git(self.d + '/over.git', 'rev-parse', 'main')), (z, head)); self.assertIn('OVERLEAF P1', loop.collect(self.p))
        q = self.p.q('overleaf', 'p1', 'conflict', RES); m = util.read(q); self.assertTrue(latex.MARK.search(m)); self.assertIn('still contains marks', self.round(1, resolved=True)); r = re.sub(r'(?s)<{7} [^\n]*\n(.*?)={7}\n.*?>{7} [^\n]*\n', r'\1', m); util.write(q, r); self.round(1); self.assertEqual(util.read(q), r)          # a round meanwhile keeps the work
        self.person('Changed there.', 'Changed there again.'); self.assertIn('changed again on Overleaf', self.round(1, resolved=True)); m = util.read(q); self.assertTrue(latex.MARK.search(m)); self.assertIn('Changed here.', m); self.assertIn('Changed there again.', m); self.assertIn('Changed there again.', self.there()); self.round(1); self.assertEqual(util.read(q), m); util.write(q, re.sub(r'(?s)<{7} [^\n]*\n(.*?)={7}\n.*?>{7} [^\n]*\n', r'\1', m)); self.round(resolved=True); self.assertIn('Changed here.', self.there()); self.assertEqual(self.round(), 'no change'); self.assertNotIn('OVERLEAF P1', loop.collect(self.p))
    def test_change_elsewhere_after_the_conflict_is_kept(self):
        self.joined(); self.person(L3, 'Changed there.'); self.change(L3, 'Changed here.'); self.assertIn('CONFLICT', self.round(1)); q = self.p.q('overleaf', 'p1', 'conflict', RES); util.write(q, re.sub(r'(?s)<{7} [^\n]*\n(.*?)={7}\n.*?>{7} [^\n]*\n', r'\1', util.read(q)).replace('Changed here.', 'Put right.')); r = util.read(q)
        self.person(L1, 'Late there. ' + L1); self.change('\\section{Results}', '\\section{Results} % src: late here'); self.assertIn('CONFLICT', self.round(1)); self.assertEqual(util.read(q), r); self.round(resolved=True)
        for t in (self.read(), self.there()): self.assertIn('Late there. ', t); self.assertIn('Put right.', t); self.assertNotIn('Changed', t)
        self.assertIn('% src: late here', self.read()); self.assertEqual(self.round(), 'no change')
    def test_only_the_empty_template_counts_as_empty(self):
        t = '\\documentclass{article}\n\\usepackage{graphicx} %% Required for inserting images\n\n\\title{A name}\n\\author{A B}\n\\date{December 2026}\n\n\\begin{document}\n\\maketitle\n\\section{Introduction}\n%s\n\\end{document}\n'
        self.assertTrue(overleaf.blank(t % '')); self.assertTrue(overleaf.blank('')); [self.assertFalse(overleaf.blank(x)) for x in (t % 'A sentence.', 'Two notes', '\\documentclass{article}\\newcommand{\\x}{y}', t % '\\input{a}')]
    def test_same_new_file_on_both_sides(self):
        self.joined(); self.there(); self.wr('extra.tex', 'Theirs.\n'); self.send(); self.x.write('p1/extra.tex', 'Ours.\n'); self.assertIn('CONFLICT', self.round(1)); m = util.read(self.p.q('overleaf', 'p1', 'conflict', 'extra.tex')); self.assertIn('Ours.', m); self.assertIn('Theirs.', m); self.assertEqual(self.read('extra.tex'), 'Ours.\n')
    def test_change_there_that_does_not_compile(self):
        self.joined(); self.person(L3, '\\nosuchcommand'); z = self.read(); self.assertIn('does not compile', self.round(1)); self.assertEqual(self.read(), z); self.assertIn('OVERLEAF P1', loop.collect(self.p)); self.person('\\nosuchcommand', 'Right again.'); self.round(); self.assertIn('Right again.', self.read())
    def test_somebody_is_faster(self):
        self.joined(); self.change(L3, 'Ours. ' + L3); real = overleaf.Joined.push
        def late(s, *a, **k): self.there(); self.wr('readme.txt', 'hello'); self.send(); return real(s, *a, **k)
        overleaf.Joined.push = late
        try: self.assertIn('faster', self.round(1))
        finally: overleaf.Joined.push = real
        self.assertNotIn('OVERLEAF P1', overleaf.alerts(self.p)); self.assertNotIn('Ours.', self.there()); self.round(); self.assertIn('Ours.', self.there()); self.assertEqual(self.there('readme.txt'), 'hello')
    def test_personal_data_stay_here(self):
        self.joined(); head = git(self.d + '/over.git', 'rev-parse', 'main')
        for w in ('/Users' + '/someone/x', 'someone@example.org', '% see /home' + '/someone/x', 'gh' + 'p_' + 'a1' * 18): z = self.read(); self.change(L3, L3 + ' ' + w); self.assertIn('personal data', self.round(1)); self.x.write('p1/' + RES, z)
        self.assertEqual(git(self.d + '/over.git', 'rev-parse', 'main'), head); self.assertEqual(self.round(), 'no change')
    def test_files_that_are_not_taken(self):
        self.joined(); self.there()
        for f in ('AGENTS.md', '.claude/settings.json', 'run.sh', 'latexmkrc'): self.wr(f, 'x')
        self.wr('notes.txt', 'ok'); self.send(); self.round(); self.assertEqual(self.read('notes.txt'), 'ok')
        for f in ('AGENTS.md', '.claude', 'run.sh', 'latexmkrc'): self.assertFalse(os.path.exists(self.x.root + '/p1/' + f), f)
        self.assertEqual(self.round(), 'no change'); self.assertEqual(self.there('AGENTS.md'), 'x')
    def test_paper_that_exists_on_overleaf_only(self):
        F = {f: x.decode() for f, x in self.s.ours().items()}; shutil.move(self.x.root + '/p1', self.d + '/away'); os.makedirs(self.x.root + '/p1'); self.begin(F); s = self.s = latex.Paper(self.p, self.p.papers[0]); self.assertIn('would take', self.round(what='join', dry=True)); self.assertIn('taken from', self.round(what='join')); self.assertEqual({f: self.read(f) for f in F}, F); self.assertEqual(self.round(), 'no change'); self.person(L3, 'There.'); self.round(); self.assertIn('There.', self.read()); self.change('There.', 'Here.'); self.round(); self.assertIn('Here.', self.there()); self.assertIn('% src', self.there())
    def test_paper_on_both_sides(self):
        F = {f: x.decode() for f, x in self.s.ours().items()}; self.begin({**F, RES: F[RES].replace(L3, 'Another end.')}); head = git(self.d + '/over.git', 'rev-parse', 'main'); self.assertIn('differ', self.round(1, what='join')); self.assertEqual(git(self.d + '/over.git', 'rev-parse', 'main'), head); self.assertIn(L3, self.read())
    def test_main_file_with_another_name(self):
        os.rename(self.x.root + '/p1/main.tex', self.x.root + '/p1/bread.tex'); os.path.exists(self.x.root + '/p1/main.pdf') and os.remove(self.x.root + '/p1/main.pdf'); self.set('draft = "p1/main.pdf"', 'draft = "p1/bread.pdf"'); self.joined(); self.assertIn('An invented paper', self.there('bread.tex')); self.assertEqual(self.there('main.tex'), ''); self.assertEqual(self.round(), 'no change'); self.assertFalse(os.path.exists(self.x.root + '/p1/main.tex'))
    def test_text_of_its_own_is_no_template(self): self.begin({'main.tex': '\\documentclass{article}\n\\begin{document}\nA text.\n\\end{document}\n'}); self.assertIn('differ', self.round(1, what='join')); self.assertIn('A text.', self.there('main.tex'))
    def test_login_never_stands_in_the_address(self):
        a = 'https://git:' + 'x' * 12 + '@git.example.org/1'; self.set(self.d + '/over.git', a); t = self.x.agraph('overleaf', 'join', 'P1', ok=1); self.assertIn('password or token', t); self.assertNotIn('x' * 12, t); self.assertIn('password or token', self.x.agraph('check'))
        self.set(a, 'https://git@git.example.org/1'); t = self.x.agraph('overleaf', 'join', 'P1', ok=1); self.assertIn('credential helper', t); self.assertFalse(os.path.exists(self.p.q('overleaf', 'p1', 'state.json')))
        with self.assertRaises(latex.Stop) as e: overleaf.git(None, 'clone', '-q', 'https://git.example.org/abc', self.d + '/no')
        self.assertNotIn('example.org', str(e.exception)); self.assertIn('not allowed', str(e.exception))
    def test_reading_only_and_trial(self):
        self.joined(); self.change(L3, 'Ours. ' + L3); z = git(self.d + '/over.git', 'rev-parse', 'main'); self.assertIn(RES, self.round(dry=True)); self.set('[draft]\n', '[overleaf]\nsend = false\n\n[draft]\n'); self.assertIn('not sent', self.round()); self.assertEqual(git(self.d + '/over.git', 'rev-parse', 'main'), z); self.person(L1, 'There. ' + L1); self.round(); self.assertIn('There. ', self.read()); self.assertNotIn('OVERLEAF P1', overleaf.alerts(self.p))
    def test_loop_does_it(self):
        self.joined(); self.change(L3, 'Ours. ' + L3); os.utime(self.p.q('overleaf', 'p1', 'last.json')); r = overleaf.last(self.s); overleaf.turn(self.p); self.assertNotIn('Ours. ', self.there()); util.save(self.p.q('overleaf', 'p1', 'last.json'), dict(r, at=0)); self.x.agraph('_turn'); self.assertIn('Ours. ', self.there()); self.assertIn('Overleaf, Rising of dough: sent', self.x.read('queue/log.txt'))
        self.x.agraph('pause'); self.change('Ours. ', 'Paused. '); util.save(self.p.q('overleaf', 'p1', 'last.json'), dict(r, at=0)); self.x.agraph('_turn'); self.assertNotIn('Paused. ', self.there())
    def test_comments_come_back(self):
        """Random changes there: our comments are kept, and what goes out is exactly the text of Overleaf"""
        G = random.Random(1); r = overleaf.rule(self.p)
        for f, x in {**{f: x.decode() for f, x in self.s.ours().items()}, 'z.tex': '% src: a\nfirst % src: b\nword% src: c\n% ordinary\n5\\% % src: d\n\n% src: e\n% src: f\nlast'}.items():
            b = f.endswith('.bib'); e = overleaf.export(x, set(), r, b); self.assertNotIn('% src', e); self.assertEqual(overleaf.lift(x, e, set(), r, b), x)
            for _ in range(60):
                l = e.split('\n')
                for _ in range(G.randint(1, 5)):
                    i = G.randrange(len(l)); o = G.random()
                    if o < .4: l[i] += ' changed'
                    elif o < .6: l.insert(i, 'new line')
                    elif len(l) > 2: y = l.pop(i); o < .8 or l.insert(G.randrange(len(l)), y)
                overleaf.lift(x, '\n'.join(l), set(), r, b)
        self.assertEqual(overleaf.lift('a % src: q\nb', 'a new\nb', set(), r), '% src: q\na new\nb')


@unittest.skipUnless(HAVE and shutil.which('tectonic'), 'tectonic or poppler is not installed')
class RealLatex(Base):
    def setUp(self):
        super().setUp(); self.set(f'command = "{sys.executable} {self.tmp.name}/latex.py"', 'network = false'); ok, why = self.s.works({})
        if not ok and re.search(r'not found|cache|network|fetch', why): self.skipTest('the packages of tectonic are not on this machine: ' + why[:100])
        self.assertTrue(ok, why)
    def test_places_in_the_pdf(self):
        draft.draw(self.p); D = json.loads(self.x.read('pages/draft-p1/data/info.json'))['drafts'][0]; T = json.loads(self.x.read('pages/draft-p1/data/sync/d0.json')); self.assertEqual((D['size'], D['title'], D['why']), ([595.28, 841.89], 'Resting time and the height of a loaf', '')); i = T['files'].index(RES); r = T['pages']['1']; self.assertIn(4, [r[j + 4] for j in range(0, len(r), 5) if r[j + 3] == i])
    def test_missing_bibliography_style(self):
        self.assertEqual(self.s.works({})[0], True); t = self.read('main.tex'); m = re.search(r'\\bibliographystyle\{(\w+)\}', t); ok, why = self.s.works({'main.tex': t.replace(m[0], '\\bibliographystyle{nosuchstyle}').encode()}); self.assertFalse(ok); self.assertIn('nosuchstyle', why)
    def test_a_change_cannot_read_other_files(self):
        self.x.write('secret.tex', 'Kept back.'); n = self.n = 5; t = self.read(); edits.take_in(self.s, 'd0-r', dict(path=RES, base=t, text=t + '\\input{' + self.x.root + '/secret.tex}', at=n, after=[])); edits.turn(self.p); e = edits.saves(self.s)[0]; self.assertEqual(e['state'], 'error', e); self.assertEqual(self.read(), t)


if __name__ == '__main__': unittest.main()
