"""The approval function: it writes a record only for a verified owner, a waiting item, its exact version."""

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import approvals

CLOUD = Path(__file__).resolve().parent.parent / 'cloud'
sys.path.insert(0, str(CLOUD))
import approve_handler as h  # noqa: E402

V1 = 'a' * 40
PAGE = {
    'waiting': [
        {'item': 'card-1', 'version': V1, 'values': ['approve', 'hold']},
        {'item': 'card-2', 'version': 'b' * 40, 'values': ['drop', 'more']},
    ]
}
ALLOWED = ['Olive']
NOW = '2030-01-01T10:00:00Z'


class Memory:
    """The store as the handler sees it: names, get, put. Nothing else."""

    def __init__(self):
        self.files = {}

    def names(self):
        return sorted(self.files)

    def get(self, name):
        return self.files[name]

    def put(self, name, text):
        if name in self.files:
            return False
        self.files[name] = text
        return True


def event(**kw):
    e = {'identity': 'olive', 'item': 'card-1', 'version': V1, 'value': 'approve'}
    e.update(kw)
    return e


class Handle(unittest.TestCase):
    def setUp(self):
        self.store = Memory()

    def go(self, ev, page=PAGE, allowed=ALLOWED):
        return h.handle(ev, self.store, page, allowed=allowed, now=NOW)

    def refused(self, ev, why, **kw):
        ok, text = self.go(ev, **kw)
        self.assertFalse(ok, text)
        self.assertIn(why, text)
        self.assertEqual(self.store.files, {})

    def test_a_request_with_no_verified_identity_is_refused(self):
        self.refused(event(identity=None), 'signed in')
        self.refused(event(identity=''), 'signed in')
        e = event()
        del e['identity']
        self.refused(e, 'signed in')

    def test_an_identity_not_on_the_list_is_refused(self):
        self.refused(event(identity='mallory'), 'not allowed')

    def test_an_empty_allowed_list_refuses_everyone(self):
        self.refused(event(), 'not allowed', allowed=[])

    def test_a_version_that_is_not_the_one_on_the_page_is_refused(self):
        self.refused(event(version='c' * 40), 'changed')

    def test_an_item_that_is_not_waiting_is_refused(self):
        self.refused(event(item='card-9'), 'not waiting')

    def test_a_value_the_item_does_not_offer_is_refused(self):
        self.refused(event(value='drop'), 'does not offer')

    def test_a_page_that_is_missing_or_unreadable_refuses(self):
        self.refused(event(), 'not waiting', page={})
        self.refused(event(), 'not waiting', page=None)
        self.refused(event(), 'not waiting', page={'waiting': 'x'})

    def test_a_good_request_writes_one_record_the_reader_accepts(self):
        ok, text = self.go(event(identity='OLIVE'))
        self.assertTrue(ok, text)
        self.assertEqual(len(self.store.files), 1)
        ((name, body),) = self.store.files.items()
        rec = json.loads(body)
        self.assertEqual(
            rec, {'item': 'card-1', 'version': V1, 'value': 'approve', 'who': 'olive', 'at': NOW, 'via': 'page'}
        )
        self.assertEqual(approvals.problems(rec), [])
        self.assertEqual(name, approvals.name_of(rec))  # the same name the reader checks
        self.assertEqual(text.count('.'), 1)  # one plain sentence

    def test_pressing_twice_writes_one_record(self):
        self.go(event())
        ok, text = h.handle(event(), self.store, PAGE, allowed=ALLOWED, now='2030-01-01T10:00:09Z')
        self.assertTrue(ok, text)
        self.assertEqual(len(self.store.files), 1)
        self.assertIn('already', text)

    def test_a_record_nobody_signed_does_not_stand_in_for_the_owners_signed_press(self):
        squatter = {'item': 'card-1', 'version': V1, 'value': 'approve', 'who': 'olive', 'at': NOW, 'via': 'page'}
        self.store.put(approvals.name_of(squatter), json.dumps(squatter))
        ok, text = h.handle(
            event(), self.store, PAGE, allowed=ALLOWED, now='2030-01-01T10:00:09Z', sign=lambda msg: 'c2ln'
        )
        self.assertTrue(ok, text)
        self.assertNotIn('already', text)
        self.assertEqual(len(self.store.files), 2)  # the signed record was written beside it

    def test_the_reader_honours_what_the_handler_wrote(self):
        self.go(event())
        store = approvals.Store(Path(tempfile.mkdtemp()) / 'r')
        for body in self.store.files.values():
            store.put(json.loads(body))
        items = {w['item']: w for w in PAGE['waiting']}
        ok, bad = approvals.read(
            store, approvals.Applied(Path(tempfile.mkdtemp())), {'owners': ['olive'], 'accounts': {}}, items
        )
        self.assertEqual((len(ok), bad), (1, []))


class Signing(unittest.TestCase):
    def test_the_text_the_function_signs_is_the_text_the_machine_checks(self):
        rec = {'item': 'card/1', 'version': 'v', 'value': 'approve', 'who': 'o', 'at': NOW, 'via': 'page'}
        self.assertEqual(h.signed_text(rec), approvals.signed_text(rec))
        self.assertNotIn('via', h.signed_text(rec))

    def test_the_signature_is_made_by_the_binding_and_travels_in_the_record(self):
        store = Memory()
        seen = []
        ev = event(item='card-1')
        h.handle(ev, store, PAGE, allowed=ALLOWED, now=NOW, sign=lambda m: seen.append(m) or 'c2ln')
        rec = json.loads(next(iter(store.files.values())))
        self.assertEqual(rec['sig'], 'c2ln')
        self.assertEqual(seen, [h.signed_text(rec).encode()])
        self.assertEqual(approvals.problems(rec), [])  # the reader's shape check accepts a signed record

    def test_without_a_signer_the_handler_writes_no_signature(self):
        store = Memory()
        h.handle(event(), store, PAGE, allowed=ALLOWED, now=NOW)
        self.assertNotIn('sig', json.loads(next(iter(store.files.values()))))


class Http(unittest.TestCase):
    def call(self, headers, body, **kw):
        return h.handle_http(
            headers, body, Memory(), PAGE, allowed=ALLOWED, identity_header='x-verified-user', now=NOW, **kw
        )

    def test_the_identity_comes_only_from_the_gateways_header_never_the_body(self):
        body = json.dumps({'item': 'card-1', 'version': V1, 'value': 'approve', 'identity': 'olive'})
        status, text = self.call({}, body)
        self.assertEqual(status, 401)
        status, text = self.call({'X-Verified-User': 'olive'}, body)
        self.assertEqual(status, 200, text)

    def test_a_bad_body_is_a_400_and_a_refusal_is_a_403(self):
        self.assertEqual(self.call({'x-verified-user': 'olive'}, 'nope')[0], 400)
        body = json.dumps({'item': 'card-1', 'version': V1, 'value': 'drop'})
        self.assertEqual(self.call({'x-verified-user': 'olive'}, body)[0], 403)

    def test_a_large_body_is_refused_unread(self):
        self.assertEqual(self.call({'x-verified-user': 'olive'}, 'x' * 100000)[0], 413)


class DirStoreTest(unittest.TestCase):
    def test_a_folder_store_is_write_once(self):
        s = h.DirStore(Path(tempfile.mkdtemp()) / 'r')
        self.assertTrue(s.put('a.json', '{}'))
        self.assertFalse(s.put('a.json', '{"x":1}'))
        self.assertEqual(s.get('a.json'), '{}')
        self.assertEqual(s.names(), ['a.json'])


class Imports(unittest.TestCase):
    def test_the_handler_imports_nothing_outside_the_standard_library(self):
        tree = ast.parse((CLOUD / 'approve_handler.py').read_text())
        names = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                names |= {a.name.split('.')[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                self.assertEqual(n.level, 0, 'no relative imports')
                names.add(n.module.split('.')[0])
        std = {'hashlib', 'json', 'os', 'tempfile', 're', 'datetime', 'pathlib'}
        self.assertEqual(names - std, set())


if __name__ == '__main__':
    unittest.main()
