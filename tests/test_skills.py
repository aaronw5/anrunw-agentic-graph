"""Skills: filled in, installed, renewed, left alone when somebody changed them; agraph leaks; a drawing for a trial; the picture of a page."""
import os, re, shutil, subprocess, sys, unittest
import test_all as T
from test_all import E, Project, util
from agraph import check, leaks, skills
NAMES = ['change-page', 'cluster-job', 'paper-writing-loop', 'publish-repository', 'start-agent', 'test-plan']


def tearDownModule(): T.tearDownModule()


class Skills(T.Base):
    def at(self, n, d='.claude/skills'): return f'{d}/{n}/SKILL.md'
    def test_each_is_filled_in_and_installed(self):
        x, p = self.project(); self.assertEqual(sorted(skills.files(p)), NAMES); t = x.agraph('skill', ok=0)
        for n in NAMES:
            a = x.read(self.at(n)); self.assertNotIn('{{', a); self.assertTrue(a.startswith(f'---\nname: {n}\ndescription: ')); self.assertNotIn(x.root, a); self.assertNotIn(T.R, a); self.assertIn(f'\n{n}: ', '\n' + t)
            s = x.agraph('skill', n, ok=0); self.assertTrue(s.startswith('# ')); self.assertIn('./agraph', s); head = a.split('\n---', 1)[0].split('\n'); self.assertEqual(len(head), 3); self.assertNotIn(': ', head[2].removeprefix('description: ')); self.assertLess(len(head[2]), 1000)
        self.assertIn(', '.join(NAMES), x.agraph('skill', 'nothing', ok=1)); self.assertNotIn('missing', x.agraph('skills', ok=0))
    def test_commands_and_roles_they_name_exist(self):
        x, p = self.project(); helped = x.agraph('help'); roles = {f[:-3] for f in os.listdir(T.R + '/roles')}; text = ''.join(util.read(f) for f in skills.files(p).values())
        for c in set(re.findall(r'`agraph ([a-z]+)', text)): self.assertRegex(helped, rf'(?m)(^  |\s{{2,}}|\| ){c}\b', c)
        for r in set(re.findall(r'`([a-z]+_[a-z]+)`', text)) | {'reviewer', 'proposals', 'writer'}: self.assertIn(r, roles)
        for f in set(re.findall(r'AGRAPH/([\w/.]+\.\w+)', text)) | set(re.findall(r'`(docs/\w+\.md)`', text)): self.assertTrue(os.path.isfile(os.path.join(T.R, f)), f)
        for n in set(re.findall(r'skill ([a-z]+-[a-z-]+)', text)): self.assertIn(n, NAMES)
    def test_renewed_and_left_alone(self):
        x, p = self.project(); a, b = self.at('cluster-job'), self.at('test-plan'); old = x.read(a); x.write('agraph.toml', x.read('agraph.toml').replace('[context]', '[files]\nstate = "RESULTS.md"\n\n[context]', 1)); x.write(b, x.read(b) + 'Our own line.\n'); mine = x.read(b); os.rename(x.root + '/STATE.md', x.root + '/RESULTS.md')
        self.assertRegex(x.agraph('skills', ok=1), r'old +\.claude/skills/cluster-job'); self.assertIn('older than agraph', check.main(Project(x.root))[1]); t = x.agraph('skills', '--install', ok=0)
        self.assertIn('RESULTS.md', x.read(a)); self.assertNotEqual(old, x.read(a)); self.assertEqual(mine, x.read(b)); self.assertIn('test-plan/SKILL.md is not as agraph wrote it', t); x.agraph('skills', ok=0); self.assertNotIn('older than agraph', check.main(Project(x.root))[1])
    def test_own_version_and_own_skill(self):
        x, p = self.project(); x.write('agents/skills/cluster-job.md', '---\nname: cluster-job\ndescription: ours\n---\n# Jobs\nIn {{project}}.\n'); x.write('agents/skills/bake-bread.md', '---\nname: bake-bread\ndescription: loaves\n---\n# Bread\n'); x.agraph('skills', '--install', ok=0)
        self.assertIn('In bread.', x.read(self.at('cluster-job'))); self.assertIn('# Bread', x.read(self.at('bake-bread'))); self.assertIn('bake-bread: loaves', x.agraph('skill', ok=0))
    def test_where_each_program_looks(self):
        x, p = self.project(); toml = x.read('agraph.toml'); x.write('agraph.toml', toml.replace('use = ["claude_code"]', 'use = ["codex"]')); x.agraph('skills', '--install', ok=0); self.assertIn('# ', x.read(self.at('cluster-job', '.agents/skills')))
        x.write('agraph.toml', toml.replace('use = ["claude_code"]', 'use = ["files"]')); self.assertIn('agraph skill <name>', x.agraph('skills', '--install', ok=0))
    def test_folder_outside_is_not_written_by_init(self):
        x, p = self.project(); d = os.path.dirname(x.root); r = lambda n: subprocess.run([sys.executable, T.R + '/agraph', 'init', f'{d}/{n}', '--name', n, '--jobs', 'none', '--program', 'claude_code', '--paper', 'P1:Jam', '--session-folder', '..', '--no-hooks'], stdin=subprocess.DEVNULL, capture_output=True, text=True)
        a = r('jam'); self.assertEqual(a.returncode, 0, a.stderr); self.assertIn('skills --install puts them into ' + os.path.realpath(d), a.stdout); self.assertFalse(os.path.exists(d + '/.claude')); g = lambda n: subprocess.run([d + f'/{n}/agraph', 'skills', '--install'], capture_output=True, text=True).stdout; g('jam'); f = d + '/.claude/skills/cluster-job/SKILL.md'; self.assertIn('(`jam/`', util.read(f))
        r('tea'); self.assertIn('from another project', g('tea')); self.assertIn('(`jam/`', util.read(f))


class Leaks(T.Base):
    def repo(self):
        x, p = self.project(); d = os.path.dirname(x.root) + '/pub'; os.makedirs(d); g = lambda *a: subprocess.run(['git', '-C', d, *a], capture_output=True, text=True); g('init', '-q'); g('config', 'user.name', 'baker'); g('config', 'user.email', '1+baker@users.noreply.github.com'); return x, d, g
    def commit(self, d, g, text, m='A change'): util.write(d + '/a.txt', text); g('add', '-A'); g('commit', '-qm', m)
    def test_found_in_files_history_messages_and_authors(self):
        x, d, g = self.repo(); self.commit(d, g, 'Nothing here but 1+baker@users.noreply.github.com.\n'); t = x.agraph('leaks', d, ok=0); self.assertIn('nothing found', t); self.assertIn('private.words in agraph.toml is empty', t); self.assertIn('baker', t)
        x.write('agraph.toml', x.read('agraph.toml') + '\n[private]\nwords = ["Oldmill"]\n'); self.commit(d, g, 'In the kitchen of Oldmill.\n'); self.assertIn('a.txt:1: word "Oldmill"', x.agraph('leaks', d, ok=1)); self.commit(d, g, 'In a kitchen.\n'); t = x.agraph('leaks', d, ok=1); self.assertIn('in the history', t); self.assertIn('1 places', t)
        self.commit(d, g, 'In a kitchen again.\n', 'As oldmill said'); self.assertIn('commit ', x.agraph('leaks', d, ok=1))
        for a, b in (('/Us' + 'ers/somebody/x', 'home folder'), ('me@' + 'firm.com', 'e-mail'), ('gh' + 'p_' + 'a' * 36, 'GitHub token')): util.write(d + '/b.txt', a); g('add', 'b.txt'); self.assertIn(b, x.agraph('leaks', d, '--staged', ok=1)); util.write(d + '/b.txt', 'x'); g('add', 'b.txt'); x.agraph('leaks', d, '--staged', ok=0)
        g('config', 'user.name', 'Oldmill'); g('config', 'user.email', 'o@' + 'mill.com'); self.commit(d, g, 'More.\n'); t = x.agraph('leaks', d, ok=1); self.assertIn('address other than', t); self.assertIn('name of an author', t)
    def test_part_of_a_word_and_allowed(self):
        x, d, g = self.repo(); self.commit(d, g, 'Rye bread, dryer. Write to me@' + 'firm.com.\n'); x.write('agraph.toml', x.read('agraph.toml') + '\n[private]\nwords = ["rye", "ryer"]\nallowed = ["rye", "me@' + 'firm.com"]\n'); x.agraph('leaks', d, ok=0)
    def test_only_the_top_folder(self): x, d, g = self.repo(); os.makedirs(d + '/sub'); self.assertIn('not the top folder', x.agraph('leaks', d + '/sub', ok=1)); self.assertIn('usage', x.agraph('leaks', ok=1))


class Trial(T.Base):
    def test_drawing_elsewhere_leaves_the_pages_alone(self):
        x, p = self.project(); x.agraph('draw', ok=0); f = ('pages/agents/index.html', 'pages/experiments-p1/index.html', 'queue/page_agents.json', 'queue/page_experiments-p1.json'); before = [os.stat(x.root + '/' + a).st_mtime_ns for a in f]; x.write('experiments/plans/PLAN_new.md', '# New\n')
        x.agraph('draw', '--to', x.root + '/scratch/t', ok=0); self.assertEqual(before, [os.stat(x.root + '/' + a).st_mtime_ns for a in f]); self.assertIn('plan-new', ' '.join(os.listdir(x.root + '/scratch/t/experiments-p1/data/study'))); self.assertIn('a folder of its own', x.agraph('draw', '--to', x.root + '/pages', ok=1))
    def test_save_says_what_it_leaves(self): x, p = self.project(); x.write('notes/new.md', 'x'); self.assertIn('written in the last', x.agraph('save', ok=0))
    @unittest.skipUnless(shutil.which('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome') or shutil.which('chromium') or shutil.which('google-chrome'), 'no Chrome')
    def test_picture_and_errors_of_a_page(self):
        x, p = self.project(); x.write('good.html', '<p>Bread</p>'); x.write('bad.html', '<script>bread.rise()</script>'); r = lambda *a: subprocess.run([sys.executable, T.R + '/tools/page_picture.py', *a], capture_output=True, text=True, cwd=x.root)
        self.assertEqual(r('good.html', 'g.png', '--width', '380').returncode, 0); self.assertTrue(os.path.getsize(x.root + '/g.png') > 500); b = r('bad.html', 'b.png'); self.assertEqual(b.returncode, 1); self.assertIn('bread is not defined', b.stdout)


if __name__ == '__main__': unittest.main()
