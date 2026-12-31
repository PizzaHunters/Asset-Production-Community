"""Set TONGSIM_TEST_BROWSER to Edge or Chrome to run these offline UI tests.

The browser uses a temporary profile and synthetic data. No live workbench,
asset index, repair operation or UE project is required.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
BROWSER = os.environ.get("TONGSIM_TEST_BROWSER")


@unittest.skipUnless(BROWSER, "Set TONGSIM_TEST_BROWSER to a Chromium executable")
class BrowserTests(unittest.TestCase):
    def check_page(self, html, steps, *, setup="", width=1200):
        harness = """
        <script>
        document.addEventListener('DOMContentLoaded', async () => {
          const one = selector => document.querySelector(selector);
          const check = (ok, msg) => { if (!ok) throw Error(msg) };
          const tick = () => new Promise(resolve => setTimeout(resolve, 10));
          try {
            %s
            document.body.textContent = 'UI_OK';
          } catch (error) {
            document.body.textContent = 'UI_ERROR ' + error.stack;
          }
        });
        </script>
        """ % steps
        html = html.replace("</head>", setup + "</head>").replace("</body>", harness + "</body>")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("ui.js", "repair-ui.js", "style.css", "brand.svg"):
                shutil.copyfile(HERE / name, root / name)
            page = root / "test.html"
            page.write_text(html, encoding="utf-8")
            result = subprocess.run(
                [BROWSER, "--headless", "--disable-gpu", "--no-first-run", "--disable-background-networking",
                 "--no-default-browser-check", "--user-data-dir=" + str(root / "profile"), f"--window-size={width},900",
                 "--virtual-time-budget=1500", "--dump-dom", page.as_uri()],
                input=b"", capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace")[-600:])
            output = result.stdout.decode("utf-8", "replace")
            self.assertTrue(">UI_OK</body>" in output, output[-600:])

    def check_workbench(self, steps):
        setup = """
        <script>
        const pending = [];
        window.fetch = (url, options) => new Promise(resolve => {
          pending.push({url, args: JSON.parse(options.body),
                        reply: data => resolve({ok: true, json: async () => data})});
        });
        </script>
        """
        self.check_page((HERE / "index.html").read_text("utf-8"), """
          const take = route => {
            const request = pending.shift();
            check(request?.url === 'api/' + route, 'expected ' + route + ', got ' + request?.url);
            return request;
          };
        """ + steps, setup=setup)

    def test_review_frame_reuse_and_appearance(self):
        self.check_workbench("""
          const reports = [{key:'BP', name:'Bottle', kind:'bp', state:'pending'}];
          take('list').reply({docs:[], tasks:[], reports});
          await tick();
          one('[data-mode=dark]').click();
          one('#recent button').click();
          const frame = one('#frames iframe');
          check(getComputedStyle(frame).colorScheme === 'dark', 'dark frame');
          one('[data-nav=home]').click();
          one('#opened button').click();
          one('[data-mode=light]').click();
          check(one('#frames iframe') === frame && !frame.hidden, 'review frame was replaced');
          check(getComputedStyle(frame).colorScheme === 'light', 'light frame');
        """)

    def test_catalog_selection_keeps_latest_request_and_respects_navigation(self):
        self.check_workbench("""
          const catalog = {key:'library', name:'Library', date:'2026-12-31 12:00', count:2};
          take('list').reply({catalog, docs:[], tasks:[], reports:[]});
          await tick();
          const openCatalog = () => one('[data-nav=catalog]').click();
          const choose = path => {
            const source = one('#frames iframe').contentWindow;
            window.dispatchEvent(new MessageEvent('message', {
              source, data:{type:'useForReview',path}
            }));
            return take('catalog-bp');
          };
          openCatalog();
          const first = choose('/Game/BP_A'), last = choose('/Game/BP_B');
          last.reply({key:'B', path:'BP_B.uasset'});
          await tick();
          first.reply({key:'A', path:'BP_A.uasset'});
          await tick();
          check(one('#file').textContent.includes('BP_B.uasset'), 'older BP replaced selection');

          openCatalog();
          const abandoned = choose('/Game/BP_A');
          one('[data-nav=tasks]').click();
          openCatalog();
          abandoned.reply({key:'A', path:'BP_A.uasset'});
          await tick();
          check(!one('#viewer').hidden, 'returning to catalog revived an old request');
          one('[data-nav=home]').click();
          one('#run').click();
          const run = take('run');
          check(run.args.kind === 'bp' && run.args.key === 'B', 'wrong BP sent to inspection');
        """)

    def test_refresh_changed_document_and_catalog_keeps_review_draft(self):
        self.check_workbench("""
          const list = (doc, cat) => ({
            tasks:[], reports:[{key:'BP', name:'Bottle', kind:'bp', state:'pending'}],
            catalog:{key:'library', date:'2026-12-31 12:00', count:2, fileVersion:cat},
            docs:[{key:'doc', group:'Standards', name:'Overview', fileVersion:doc}]
          });
          const update = async value => {
            one('#refresh').click();
            take('list').reply(value);
            await tick();
          };
          take('list').reply(list('a','1'));
          await tick();
          one('#recent button').click();
          const review = one('#frames iframe');
          one('[data-nav=docs]').click();
          take('doc').reply({text:'Original', path:'overview.md'});
          await tick();
          await update(list('b','1'));
          take('doc').reply({text:'Changed', path:'overview.md'});
          await tick();
          check(one('#doc').textContent.endsWith('Changed'), 'stale specification');
          one('[data-nav=catalog]').click();
          const first = one('#frames iframe:not([hidden])');
          await update(list('b','1'));
          check(first.isConnected, 'unchanged catalog unnecessarily reset');
          await update(list('b','2'));
          check(!first.isConnected && one('#frames iframe:not([hidden])'), 'stale catalog');
          one('#opened button').click();
          check(review.isConnected && !review.hidden, 'unsaved review frame was replaced');
        """)

    def test_triangle_budget(self):
        self.check_workbench("""
          take('list').reply({docs:[], tasks:[], reports:[]});
          one('#pick').click();
          take('pick').reply({key:'sample', path:'sample.fbx'});
          await tick();
          for (const value of ['0', '-1', '1.5', '5e3', '1000000000000']) {
            one('#limit').value = value;
            one('#run').click();
            await tick();
            check(!one('#error').hidden && !pending.length, 'invalid budget sent: ' + value);
          }
          one('#limit').value = '3000';
          one('#run').click();
          check(take('run').args.limit === '3000', 'valid budget rejected');
        """)

    def test_initial_docs_and_repeated_selection(self):
        self.check_workbench("""
          one('[data-mode=dark]').click();
          check(getComputedStyle(document.documentElement).colorScheme === 'dark', 'dark theme');
          one('[data-nav=docs]').click();
          const docs = [{key:'doc', group:'Standards', name:'Overview'}];
          take('list').reply({docs, tasks:[], reports:[]});
          await tick();
          take('doc').reply({text:'First document', path:'overview.md'});
          await tick();
          check(one('#doc').textContent.includes('First document'), 'empty initial document');
          one('#doclist button').click();
          one('#doclist button').click();
          const oldDoc = take('doc'), newDoc = take('doc');
          newDoc.reply({text:'Latest', path:'overview.md'});
          oldDoc.reply({text:'Duplicate', path:'overview.md'});
          await tick();
          check(one('#doc').textContent.endsWith('Latest'), 'duplicate document response');
        """)

    def test_repair_preview_out_of_order(self):
        self.check_workbench("""
          const reports = ['A','B'].map(key => ({key, name:key, kind:'qc', state:'fail'}));
          take('list').reply({docs:[], tasks:[], reports});
          await tick();
          const preview = i => {
            one('[data-nav=reports]').click();
            one('#records').children[i].click();
            one('#repair-preview').click();
            return take('repair-preview');
          };
          const plan = key => ({version:'v'+key, source:key, count:1, manual:[],
            actions:[{id:key, kind:'layout', inputs:[key], target:'out/'+key}]});
          const a = preview(0), b = preview(1);
          b.reply(plan('B'));
          await tick();
          a.reply(plan('A'));
          await tick();
          check(one('#fixbox').open && one('#fix-sub').textContent.startsWith('B'), 'wrong preview');
          one('#fix-apply').click();
          const args = take('repair-apply').args;
          check(args.key === 'B' && args.version === 'vB' && args.selected.join() === 'B',
                'stale repair plan: ' + JSON.stringify(args));
        """)

    def test_catalog(self):
        template = ROOT / "04-asset-search/scripts/catalog.html"
        items = [{"kind": "object", "cls": "Blueprint", "path": f"/Game/BP_{i}", "name": f"BP_{i}"}
                 for i in range(26)]
        items[-1].update(components=["TWGripAnimComponent"], templates=["GripSocket_01"])
        data = {"stats": {"object": len(items)}, "items": items}
        self.check_page(template.read_text("utf-8").replace("__CATALOG_JSON__", json.dumps(data)), """
          const q = one('#q');
          one('#pages button:last-child').click();
          one('#grid button:last-child').click();
          one('#listBtn').click();
          check(one('#pages [aria-current]').textContent === '2', 'page reset');
          check(one('#detail .path').textContent === '/Game/BP_25', 'lost selection');
          q.value = 'gripSocket';
          one('#searchBtn').click();
          check(one('#grid').childElementCount === 1, 'template search');
          q.dispatchEvent(new CompositionEvent('compositionstart'));
          q.value = 'no match';
          q.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter'}));
          check(one('#empty').hidden, 'premature search');
          q.dispatchEvent(new CompositionEvent('compositionend'));
          check(!one('#empty').hidden, 'search after composition');
          q.value = 'bp TWGripAnimComponent';
          q.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter'}));
          check(one('#grid').childElementCount === 1 &&
                one('#detail .path').textContent === '/Game/BP_25', 'component search');
        """)

    def test_review_filters(self):
        template = ROOT / "10-asset-interaction/scripts/review.html"
        data = {"items": [{"key": "collision"}],
                "record": {"tester": "", "build": "", "checks": {"collision": {"status": "pending", "actual": ""}}}}
        self.check_page(template.read_text("utf-8").replace("__REVIEW_JSON__", json.dumps(data)), """
          const box = one('details.item'), field = one('textarea');
          one('#filters button:nth-child(2)').click();
          one('input[value=failed]').click();
          field.focus();
          for (const text of ['未','未通过']) {
            field.value = text;
            field.dispatchEvent(new Event('input'));
            await tick();
            check(document.activeElement === field && !box.hidden, 'interrupted typing');
          }
          one('#tester').focus();
          await tick();
          check(box.hidden && !one('#empty').hidden, 'completed item left in pending');
          one('#filters button:nth-child(3)').click();
          check(!box.hidden && field.value === '未通过', 'failed item or notes lost');
          one('input[value=passed]').click();
          box.querySelector('summary').click();
          await tick();
          check(box.hidden && !one('#empty').hidden, 'passed item left in failed');
          one('#filters button').click();
          check(!box.hidden && field.value === '未通过', 'notes lost after filtering');
        """, width=390)
