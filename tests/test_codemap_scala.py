"""The Scala reader (scripts/codemap/scala.py): what a Scala file declares and imports, read by rules, and
the imports followed by (package, declared name) across Scala and Java files of one build. Every test builds a real git
project and goes through `factory map ...`."""

import re
import time
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo
from prompting import mapslice
from readers import modules

PAD = '// pad\n' * 3
S = 'src/main/scala/org/acme/'


def project():
    r = Repo()
    r.commit(
        {
            'mod1/pom.xml': '<project/>',
            'mod2/pom.xml': '<project/>',
            'mod3/pom.xml': '<project/>',
            'mod1/' + S + 'core/Model.scala': 'package org.acme.core\ncase class Model(id: Int)\ntrait Store\n'
            'object Model {\n  def apply(): Model = Model(0)\n}\n',
            'mod1/' + S + 'core/Dup.scala': 'package org.acme.core\nclass Dup\n// one\n',
            'mod2/' + S + 'core/Dup.scala': 'package org.acme.core\nclass Dup\n// two\n',
            'mod1/'
            + S
            + 'core/Util.scala': 'package org.acme.core\nobject Util {\n  val x = 1\n  class Inner\n  def f = {\n'
            '    class Local\n    1\n  }\n  private def hidden = 1\n}\nprivate class Hid\n',
            'mod1/'
            + S
            + 'core/Multi.scala': 'package org.acme.core\nclass A(\n  x: Int,\n  y: Int\n) extends B\n  with C {\n'
            '  def a = 1\n}\nabstract class AC\n  extends Foo\n  with Bar\n{\n  def inAllman = 1\n}\nclass Empty\n'
            'object O {\n  def o = 1\n}\n',
            'mod1/' + S + 'other/Model.scala': 'package org.acme.other\nclass Model\n',
            'mod2/' + S + 'util/Strings.scala': 'package org.acme.util\nobject Strings { def up(s: String) = s }\n'
            'object Unused\n',
            'mod1/' + S + 'app/App.scala': 'package org.acme.app\n\nimport org.acme.core.{Model, Store => S}\n'
            'import org.acme.util._\nimport scala.collection.mutable\nimport org.apache.spark.sql.SparkSession\n\n'
            'object App { val m: Model = ???; Strings.up("x"); val h: Helper = ??? }\n',
            'mod1/' + S + 'app/Helper.scala': 'package org.acme.app\nclass Helper\n',
            'mod1/'
            + S
            + 'app/Ghost.scala': 'package org.acme.app\n// Helper2 here\nobject Ghost { val s = "Helper2" }\n'
            '/* Helper2 /* nested */ Helper2 */\n',
            'mod1/' + S + 'app/Helper2.scala': 'package org.acme.app\nclass Helper2\n',
            'mod1/' + S + 'app/Rel.scala': 'package org.acme\npackage app\nimport util.Strings\nimport core.Model\n'
            'object Rel\n',
            'mod1/' + S + 'tools/Pk.scala': 'package org.acme\n\npackage object tools {\n  val version = "1"\n'
            '  def greet = 1\n  class Cfg\n}\n',
            'mod1/' + S + 'tools/UsesCfg.scala': 'package org.acme.tools\nobject UsesCfg { val c: Cfg = ??? }\n',
            'mod1/' + S + 'app/User.scala': 'package org.acme.app\nimport org.acme.tools.greet\nobject User\n',
            'mod1/' + S + 's3/Color.scala': 'package org.acme.s3\n\nenum Color:\n  case Red, Green\n\nobject Use:\n'
            '  def f = 1\n',
            'mod1/' + S + 's3/S3User.scala': 'package org.acme.s3x\nimport org.acme.s3.Color.{Red, Green}\n'
            'import org.acme.s3.Color.*\nobject S3User\n',
            'mod1/' + S + 'app/Blocky.scala': 'package org.acme.app\nobject B {\n  def f = {\n'
            '    import org.acme.other.Model\n    new Model\n  }\n}\n',
            'mod1/src/main/java/org/acme/core/Jv.java': 'package org.acme.core;\nimport org.acme.util.Strings;\n'
            'public class Jv {}\n',
            'mod1/' + S + 'app/FromJava.scala': 'package org.acme.app\nimport org.acme.core.Jv\nobject FromJava\n',
            'mod3/' + S + 'app/NeedsDup.scala': 'package org.acme.app3\nimport org.acme.core.Dup\nobject NeedsDup\n',
            'mod1/'
            + S
            + 'app/NeedsOwnDup.scala': 'package org.acme.app\nimport org.acme.core.Dup\nobject NeedsOwnDup\n',
        }
    )
    return r


LEDGER = (
    'package com.acme\npackage billing\npackage ledger\nimport shipping.Invoice\n'
    'import com.acme.billing.{Invoice => BInvoice, _}\nimport scala.collection.mutable\n'
    'class Ledger { def post(i: BInvoice): Unit = { import java.time.Instant; () } }\n'
)


API2 = 'package com.acme.api2\nimport com.acme.nope.Missing\nimport cats.effect.IO\nobject Api2\n'
shares = []  # the share of the imports followed, of the project `packages` builds


def packages():
    r = Repo()
    b = 'core/src/main/scala/com/acme/'
    r.commit(
        {
            'core/pom.xml': '<project/>',
            b + 'billing/ledger/Ledger.scala': LEDGER,
            b + 'billing/package.scala': 'package com.acme\npackage object billing {\n  type Money = BigDecimal\n}\n',
            b + 'billing/Invoice.scala': 'package com.acme.billing\nclass Invoice\n',
            b + 'shipping/Invoice.scala': 'package com.acme.shipping\nclass Invoice\n',
            b + 'billing/InvoiceSpec.scala': 'package com.acme.billing\nimport org.scalatest.funsuite.AnyFunSuite\n'
            'import com.acme.billing.ledger.Ledger\nclass InvoiceSpec extends AnyFunSuite { new Ledger }\n',
            b + 'routes/Api2.scala': API2,
            b + 'routes/Routes.scala': 'package com.acme.routes\nimport com.acme.billing._\n'
            'object Routes { val i = new Invoice; val m: Money = 1 }\n',
        }
    )
    assert r.run('build')[0] == 0
    shares.append(r.map()['limits']['imports']['Scala']['share'])
    return {
        f['path'].split('acme/')[1]: {(i['to'].split('acme/')[-1], i['kind']) for i in f.get('imports', [])}
        for a in r.map()['areas']
        for f in r.area(a['id'])['files']
        if f['path'].endswith('.scala')
    }


class OneAnswer(unittest.TestCase):
    def test_what_is_read_is_what_the_readers_say_for_the_plan_check_the_spec_grade_and_the_doctor(self):
        from sfk import codemap

        for path in ('src/A.scala', 'build.sbt', 'x.sc', 'nb.ipynb', 'src/app.py', 'web/a.ts'):
            self.assertTrue(codemap.reads_code(path), path)
            self.assertFalse(mapslice.counted_code(path), path)
        for path in ('q.sql', 'q.hql', 'tools/run.lua', 'Dockerfile'):
            self.assertFalse(codemap.reads_code(path), path)
            self.assertTrue(mapslice.counted_code(path), path)
        for path in ('README.md', 'data.json'):
            self.assertFalse(codemap.reads_code(path) or mapslice.counted_code(path), path)


def generated():
    """A project with a package object in most of its packages: pN holds Utils (in p0) and classes C<N>_<k>; each file
    imports a few classes of other packages (explicitly, by selector, by wildcard and relative) and some libraries."""
    files, plain = {'core/pom.xml': '<project/>'}, set()
    base = 'core/src/main/scala/com/gen/'
    for n in range(12):
        files[base + 'p%d/package.scala' % n] = 'package com.gen\npackage object p%d {\n  type T%d = Int\n}\n' % (n, n)
        files[base + 'p0/Utils.scala'] = 'package com.gen.p0\nobject Utils { def f = 1 }\n'
        for k in range(5):
            body, other = [], (n + k + 1) % 12
            path = base + 'p%d/C%d_%d.scala' % (n, n, k)
            body.append('package com.gen.p%d' % n)
            body.append('import scala.collection.mutable\nimport java.io.File\nimport org.junit.Test')
            if k == 0:
                body.append('import com.gen.p0.Utils')  # an explicit import of the central file
                plain.add(path)
            elif k == 1:
                body.append('import com.gen.p0.{Helper, Utils}')  # by selector
                plain.add(path)
            elif k == 2:
                body.append('import com.gen.p%d.C%d_0' % (other, other))  # a class that is not Utils
            elif k == 3:
                body.append('import com.gen.p0._\nobject U%d_3 { Utils.f }' % n)  # by wildcard and a use
                plain.add(path)
            body.append('class C%d_%d' % (n, k))
            files[path] = '\n'.join(body) + '\n'
    files[base + 'p0/Helper.scala'] = 'package com.gen.p0\nclass Helper\n'
    return files, plain, base + 'p0/Utils.scala'


class Measured(unittest.TestCase):
    """The importers the map reports for a central file are the ones a plain search of the imports finds."""

    @classmethod
    def setUpClass(cls):
        cls.files, cls.plain, cls.target = generated()
        cls.r = Repo()
        cls.r.commit(cls.files)
        assert cls.r.run('build')[0] == 0

    def test_the_importers_of_a_central_file_are_those_a_plain_search_finds_in_both_directions(self):
        code, out = self.r.run('reach', self.target, '--all')
        mapped = {m.group(1) for m in (re.match(r'^  (\S+) \(', ln) for ln in out.splitlines()) if m}
        self.assertEqual(mapped - self.plain, set())  # nothing the search does not find
        self.assertEqual(self.plain - mapped, set())  # nothing it finds is missed
        self.assertEqual(len(self.plain), 36)

    def test_libraries_are_external_even_where_the_project_has_package_objects_and_a_shim_in_a_library_package(self):
        r = Repo()
        r.commit(
            {
                'a/pom.xml': '<project/>',
                'a/src/main/scala/scala/collection/shim.scala': 'package scala.collection\nobject Shim\n',
                'a/src/main/scala/com/gen/App.scala': 'package com.gen\nimport scala.collection.mutable.ArrayBuffer\n'
                'import org.junit.Test\nimport testImplicits._\nobject App\n',
                'a/src/main/java/com/gen/Svc.java': 'package com.gen;\nimport org.junit.Test;\nimport scala.Tuple2;\n'
                'public class Svc {}\n',
            }
        )
        assert r.run('build')[0] == 0
        got = {
            f['path'].rpartition('/')[2]: {(i['to'], i['kind']) for i in f.get('imports', [])}
            for a in r.map()['areas']
            for f in r.area(a['id'])['files']
            if f['path'].endswith(('App.scala', 'Svc.java'))
        }
        self.assertEqual({k for _, k in got['App.scala']}, {'external'})
        self.assertEqual(got['Svc.java'], {('org.junit.Test', 'external'), ('scala.Tuple2', 'external')})


SBT = (
    'lazy val core = (project in file("core"))\nlazy val shim = (project in file("shim"))\n'
    'lazy val other = (project in file("other"))\nlazy val app = (project in file("app")).dependsOn(core)\n'
)


class Ambiguous(unittest.TestCase):
    """A name declared in two modules (the real class and a small stub), importers in a third: no importer is lost."""

    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        b = 'src/main/'
        cls.r.commit(
            {
                'build.sbt': SBT,
                'core/' + b + 'scala/org/acme/Ctx.scala': 'package org.acme\nclass Ctx\n',
                'shim/' + b + 'scala/org/acme/Ctx.scala': 'package org.acme\nclass Ctx\n// the stub\n',
                'app/' + b + 'scala/org/acme/app/A.scala': 'package org.acme.app\nimport org.acme.Ctx\nclass A\n',
                'app/'
                + b
                + 'java/org/acme/app/K.java': 'package org.acme.app;\nimport org.acme.Ctx;\npublic class K {}\n',
                'other/' + b + 'scala/org/acme/other/B.scala': 'package org.acme.other\nimport org.acme.Ctx\nclass B\n',
                'other/'
                + b
                + 'java/org/acme/other/J.java': 'package org.acme.other;\nimport org.acme.Ctx;\npublic class J {}\n',
            }
        )
        assert cls.r.run('build')[0] == 0

    def importers(self, target):
        out = self.r.run('reach', target, '--all')[1]
        rows = [re.match(r'^  (\S+) \(.*\)(, may)?$', ln) for ln in out.splitlines()]
        return {m.group(1).rpartition('/')[2]: bool(m.group(2)) for m in rows if m}, out

    def test_a_dependency_of_the_importers_module_wins_and_the_rest_are_listed_for_each_candidate_as_may(self):
        real, out = self.importers('core/src/main/scala/org/acme/Ctx.scala')
        self.assertEqual(real, {'A.scala': False, 'K.java': False, 'B.scala': True, 'J.java': True})
        self.assertIn('Marked "may": 2 of these import a name declared in more than one file', out)
        stub, _ = self.importers('shim/src/main/scala/org/acme/Ctx.scala')
        self.assertEqual(stub, {'B.scala': True, 'J.java': True})  # app depends on core, so neither A nor K

    def test_java_and_scala_importers_are_treated_alike(self):
        real, _ = self.importers('core/src/main/scala/org/acme/Ctx.scala')
        self.assertEqual(real['B.scala'], real['J.java'])
        self.assertEqual(real['A.scala'], real['K.java'])


WILD = 'package org.acme.app;\nimport org.acme.*;\npublic class Wild {}\n'


USE = 'package org.acme.use\nimport com.lib._\nclass Use { val h = Helper() }\n'


def pom(artifact, dep=None, props=''):
    deps = '<dependencies><dependency><artifactId>%s</artifactId></dependency></dependencies>' % dep if dep else ''
    return '<project><artifactId>%s</artifactId><properties>%s</properties>%s</project>' % (artifact, props, deps)


class MavenArtifactIds(unittest.TestCase):
    """A Maven dependency written with a `${property}` is read as Maven does: the property comes from the project's
    own poms; one nothing sets fits only the one module its id could mean, else the link stays `may`."""

    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        m = 'src/main/scala/org/acme/'
        cls.r.commit(
            {
                'pom.xml': pom('acme-parent', props='<sv>2.13</sv>'),
                'core/pom.xml': pom('acme-core_2.13'),
                'shim/pom.xml': pom('acme-shim_2.13'),
                'old/pom.xml': pom('acme-core_2.12'),  # so `acme-core_${sv}` fits two ids until `sv` is read
                'app/pom.xml': pom('acme-app_2.13', 'acme-core_${sv}'),
                'late/pom.xml': pom('acme-late_2.13', 'acme-shim_${unset}'),
                'twin/pom.xml': pom('acme-twin_2.13', 'acme-${which}_2.13'),
                'other/pom.xml': pom('acme-other_2.13'),
                'core/' + m + 'Ctx.scala': 'package org.acme\nclass Ctx\n',
                'shim/' + m + 'Ctx.scala': 'package org.acme\nclass Ctx\n// the stub\n',
                'app/' + m + 'A.scala': 'package org.acme\nimport org.acme.Ctx\nclass A\n',
                'late/' + m + 'L.scala': 'package org.acme\nimport org.acme.Ctx\nclass L\n',
                'twin/' + m + 'T.scala': 'package org.acme\nimport org.acme.Ctx\nclass T\n',
                'other/' + m + 'B.scala': 'package org.acme\nimport org.acme.Ctx\nclass B\n',
            }
        )
        assert cls.r.run('build')[0] == 0

    def importers(self, folder='core'):
        out = self.r.run('reach', folder + '/src/main/scala/org/acme/Ctx.scala', '--all')[1]
        rows = [re.match(r'^  (\S+) \(.*\)(, may)?$', ln) for ln in out.splitlines()]
        return {m.group(1).split('/')[0]: bool(m.group(2)) for m in rows if m}

    def test_a_property_the_projects_poms_set_decides_the_link(self):
        self.assertFalse(self.importers()['app'])

    def test_a_property_nothing_sets_fits_the_one_module_its_id_could_mean(self):
        self.assertFalse(self.importers('shim')['late'])  # `acme-shim_${unset}` fits the shim module alone

    def test_a_property_that_fits_several_modules_or_none_stays_may(self):
        got = self.importers()
        self.assertTrue(got['twin'])  # `acme-${which}_2.13` fits core, shim and others: cannot tell
        self.assertTrue(got['other'])


class MavenIdsNotAboutScala(unittest.TestCase):
    """A property in an id that has nothing to do with Scala is read the same way, and two modules whose ids differ
    only by a number stay two modules."""

    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        m = 'src/main/scala/org/acme/'
        cls.r.commit(
            {
                'pom.xml': pom('acme-parent', props='<flavour>red</flavour>').replace(
                    '</project>',
                    '<profiles><profile><properties><flavour>blue</flavour></properties></profile></profiles></project>',
                ),
                'api/pom.xml': pom('acme-api-red'),
                'api-blue/pom.xml': pom('acme-api-blue'),
                'web/pom.xml': pom('acme-web', 'acme-api-${flavour}'),
                'metrics/pom.xml': pom('metrics'),
                'metrics2/pom.xml': pom('metrics_2'),
                'dash/pom.xml': pom('dash', 'metrics_2'),
                'api/' + m + 'Api.scala': 'package org.acme\nclass Api\n',
                'api-blue/' + m + 'Api.scala': 'package org.acme\nclass Api\n// blue\n',
                'web/' + m + 'W.scala': 'package org.acme\nimport org.acme.Api\nclass W\n',
                'metrics/' + m + 'Met.scala': 'package org.acme\nclass Met\n',
                'metrics2/' + m + 'Met.scala': 'package org.acme\nclass Met\n// two\n',
                'dash/' + m + 'D.scala': 'package org.acme\nimport org.acme.Met\nclass D\n',
            }
        )
        assert cls.r.run('build')[0] == 0

    def importers(self, folder, name):
        out = self.r.run('reach', '%s/src/main/scala/org/acme/%s.scala' % (folder, name), '--all')[1]
        return {
            m.group(1).split('/')[0]: bool(m.group(2))
            for m in [re.match(r'^  (\S+) \(.*\)(, may)?$', ln) for ln in out.splitlines()]
            if m
        }

    def test_a_property_set_in_a_parent_pom_decides_the_link_whatever_it_is_about(self):
        self.assertEqual(self.importers('api', 'Api'), {'web': False})
        self.assertEqual(self.importers('api-blue', 'Api'), {})  # web depends on the other one

    def test_ids_that_differ_by_a_number_are_two_modules(self):
        self.assertEqual(self.importers('metrics2', 'Met'), {'dash': False})
        self.assertEqual(self.importers('metrics', 'Met'), {})  # dash depends on metrics_2, not on metrics


class MavenPomsAreReadInLinearTime(unittest.TestCase):
    """A pom with tags that are never closed is read in time that grows with its size, not its square; a comment
    that holds a tag name hides nothing real."""

    def graph(self, text):
        files = {'pom.xml': text, 'a/pom.xml': pom('a', 'b_${sv}'), 'b/pom.xml': pom('b_2.13')}
        return modules.graph(files)

    def test_tags_never_closed_are_read_fast(self):
        from helpers import backstop, calls_made

        for tag in ('<profiles>', '<properties>', '<parent>', '<artifactId>', '<!--', '<dependencies>'):
            counts = []
            for size in (99000, 999000):  # under 1 MB
                text = '<project><artifactId>x</artifactId>' + tag * (size // len(tag))
                with backstop(30, tag):  # a regular expression gone quadratic would take minutes at this size
                    counts.append(calls_made(self.graph, text))
            self.assertLess(counts[1], counts[0] * 15, '%s: ten times the text, %r calls' % (tag, counts))  # not 100x

    def test_an_id_with_many_unknown_parts_is_placed_in_linear_time(self):
        from helpers import calls_made

        mods = {'m%d/pom.xml' % i: pom('x' * (60 + i % 7)) for i in range(200)}
        counts = {}
        for pieces in (8, 16, 30):  # 30 is over the cap: it fits nothing
            dep = '${a}x' * pieces + 'z'
            files = {'pom.xml': pom('root', dep), **mods}
            counts[pieces] = calls_made(modules.graph, files)
            self.assertEqual(modules.graph(files), {})
        self.assertLess(counts[30], counts[8] * 3, counts)  # in step with the parts, not their square (14x)

    def test_the_cap_on_unknown_parts_is_held(self):
        for pieces, linked in ((16, True), (30, False)):  # a module that fits both
            files = {'pom.xml': pom('root', '${a}x' * pieces), 'm/pom.xml': pom('yx' * pieces)}
            self.assertEqual(modules.graph(files), {'': ['m']} if linked else {})

    def test_an_unknown_part_is_at_least_one_character_and_the_fit_is_in_order(self):
        fits = modules.fits
        self.assertTrue(fits(['acme-', '-', ''], 'acme-a-b'))
        self.assertFalse(fits(['acme-', '-', ''], 'acme--b'))  # nothing between the first piece and the next
        self.assertFalse(fits(['a', 'b', 'c'], 'acb'))  # in order
        self.assertFalse(fits(['ab', 'ba'], 'aba'))  # the pieces do not overlap
        self.assertTrue(fits(['x', ''], 'xy'))
        self.assertFalse(fits(['x', ''], 'x'))

    def test_a_doctype_with_entities_is_not_expanded(self):
        lol = (
            '<!DOCTYPE p [<!ENTITY v "2.13">'
            + ''.join('<!ENTITY e%d "&e%d;&e%d;">' % (i + 1, i, i) for i in range(40))
            + ']>'
        )
        from helpers import backstop

        with backstop(30, 'a doctype of entities'):  # expanded, 40 doublings are a terabyte: it never ends
            got = self.graph(lol + '<project><artifactId>p</artifactId><properties><sv>&v;</sv></properties>')
        self.assertEqual(got, {})  # `&v;` is only text, not 2.13: `b_&v;` fits no module, so the link is left out

    def test_each_pom_is_read_once_however_deep_it_is(self):
        files = {'pom.xml': pom('p')}
        files.update({'/'.join(['d'] * n) + '/pom.xml': pom('m%d' % n, 'p') for n in range(1, 25)})
        with mock.patch.object(modules, 'split', wraps=modules.split) as split:
            modules.graph(files)
        self.assertEqual(split.call_count, 4 * len(files))

    def test_a_comment_is_not_read_and_hides_nothing(self):
        real = '<properties><sv>2.13</sv></properties>'
        for text in (
            '<project><!-- <profiles> --><artifactId>p</artifactId>' + real,
            '<project><artifactId>p</artifactId>' + real + '<!-- <properties><sv>9</sv></properties> -->',
        ):
            self.assertEqual(self.graph(text), {'a': ['b']}, text)


class GuessesStayInTheirFolders(unittest.TestCase):
    """A file of the main folders is never linked to a file of the test folders by a guess (a wildcard, the same
    package); a wildcard link is `may`; a top-level private class is followed within its package."""

    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        m, t = 'src/main/', 'src/test/'
        cls.r.commit(
            {
                'build.sbt': SBT,
                'a/' + m + 'java/org/acme/Core.java': 'package org.acme;\npublic class Core {}\n',
                'a/' + t + 'java/org/acme/CoreTest.java': 'package org.acme;\npublic class CoreTest {}\n',
                'a/' + m + 'java/org/acme/app/Wild.java': WILD,
                'a/' + t + 'java/org/acme/app/WildTest.java': WILD.replace('Wild', 'WildTest'),
                'a/' + m + 'scala/org/acme/use/Use.scala': USE,
                'a/'
                + t
                + 'scala/org/acme/use/Helper.scala': 'package org.acme.use\nobject Helper { def apply() = 1 }\n',
                'a/' + m + 'scala/org/acme/other/Wc.scala': USE.replace('com.lib', 'org.acme.use')
                .replace('Use', 'Wc')
                .replace('use', 'other', 1),
                'a/' + m + 'scala/org/acme/pr/Priv.scala': 'package org.acme.pr\nprivate class Hidden\nclass Pub\n',
                'a/' + m + 'scala/org/acme/pr/Next.scala': 'package org.acme.pr\nclass Next { val h = new Hidden }\n',
            }
        )
        assert cls.r.run('build')[0] == 0

    def importers(self, target):
        out = self.r.run('reach', target, '--all')[1]
        rows = [re.match(r'^  (\S+) \(.*\)(, may)?$', ln) for ln in out.splitlines()]
        return {m.group(1).rpartition('/')[2]: bool(m.group(2)) for m in rows if m}

    def test_a_java_wildcard_never_links_a_main_file_to_a_test_class(self):
        self.assertNotIn('Wild.java', self.importers('a/src/test/java/org/acme/CoreTest.java'))

    def test_a_wildcard_link_is_may_and_a_test_file_importing_main_by_wildcard_still_counts(self):
        got = self.importers('a/src/main/java/org/acme/Core.java')
        self.assertEqual(got.get('Wild.java'), True)
        self.assertEqual(got.get('WildTest.java'), True)  # the control: a test may use main

    def test_a_name_from_an_unreadable_wildcard_is_not_the_same_package_class_of_a_test_file(self):
        got = self.importers('a/src/test/scala/org/acme/use/Helper.scala')
        self.assertNotIn('Use.scala', got)
        self.assertNotIn('Wc.scala', got)  # nor by a wildcard of the package that declares it

    def test_a_top_level_private_class_is_followed_within_its_package(self):
        self.assertIn('Next.scala', self.importers('a/src/main/scala/org/acme/pr/Priv.scala'))


class Packages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = packages()
        cls.share = shares[-1]

    def test_relative_imports_go_to_the_enclosing_package_that_has_the_name_not_to_a_package_object(self):
        ledger = self.got['billing/ledger/Ledger.scala']
        self.assertIn(('shipping/Invoice.scala', 'file'), ledger)  # `shipping` is under `com.acme`, not `billing`
        self.assertIn(('billing/Invoice.scala', 'file'), ledger)  # the renamed `Invoice => BInvoice`
        self.assertNotIn(('billing/package.scala', 'file'), ledger)

    def test_a_library_is_external_even_in_a_package_that_has_a_package_object(self):
        self.assertIn(('scala.collection.mutable', 'external'), self.got['billing/ledger/Ledger.scala'])
        self.assertEqual(
            self.got['billing/InvoiceSpec.scala'],
            {('org.scalatest.funsuite.AnyFunSuite', 'external'), ('billing/ledger/Ledger.scala', 'file')},
        )

    def test_the_package_object_is_linked_for_the_names_it_declares_and_by_the_wildcard_of_its_package(self):
        self.assertEqual(
            self.got['routes/Routes.scala'], {('billing/Invoice.scala', 'file'), ('billing/package.scala', 'file')}
        )  # `Invoice` is a class of the package, `Money` a type of the package object

    def test_an_import_under_a_declared_package_that_nothing_declares_is_unresolved_not_external(self):
        self.assertEqual(
            self.got['routes/Api2.scala'], {('com.acme.nope.Missing', 'unresolved'), ('cats.effect.IO', 'external')}
        )
        self.assertLess(self.share, 1.0)  # a failed project import counts against the share

    def test_an_import_after_other_code_on_a_line_is_read(self):
        self.assertIn(('java.time.Instant', 'external'), self.got['billing/ledger/Ledger.scala'])


class Scala(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = project()
        assert cls.r.run('build')[0] == 0
        cls.f = {f['path']: f for a in cls.r.map()['areas'] for f in cls.r.area(a['id'])['files']}

    def to(self, path):
        return {(i['to'], i['kind']) for i in self.f['mod1/' + S + path].get('imports', [])}

    def test_a_scala_file_is_read_by_rules_with_its_declared_names(self):
        f = self.f['mod1/' + S + 'core/Model.scala']
        self.assertEqual(f['how'], 'rules')
        self.assertEqual(
            [(s['name'], s['kind']) for s in f['symbols']],
            [('Model', 'class'), ('Store', 'trait'), ('Model', 'object'), ('Model.apply', 'def')],
        )

    def test_local_and_private_definitions_are_not_public_names(self):
        f = self.f['mod1/' + S + 'core/Util.scala']
        self.assertEqual([s['name'] for s in f['symbols']], ['Util', 'Util.x', 'Util.Inner', 'Util.f'])

    def test_a_header_over_several_lines_and_a_brace_on_its_own_line_open_the_right_scope(self):
        f = self.f['mod1/' + S + 'core/Multi.scala']
        self.assertEqual(
            [s['name'] for s in f['symbols']], ['A', 'A.a', 'AC', 'AC.inAllman', 'Empty', 'O', 'O.o']
        )  # `Empty` has no body: the next brace is `O`'s

    def test_explicit_imports_with_renames_and_selectors_a_library_is_external(self):
        got = self.to('app/App.scala')
        self.assertIn(('mod1/' + S + 'core/Model.scala', 'file'), got)  # {Model, Store => S}: the file declaring both
        self.assertIn(('scala.collection.mutable', 'external'), got)
        self.assertIn(('org.apache.spark.sql.SparkSession', 'external'), got)

    def test_a_wildcard_follows_the_names_the_file_uses_and_the_package_declares(self):
        got = self.to('app/App.scala')
        self.assertIn(('mod2/' + S + 'util/Strings.scala', 'file'), got)  # `Strings` is used
        self.assertEqual(len([g for g in got if g[1] == 'file']), 3)  # Model, Strings, Helper: not Unused's file twice

    def test_a_name_used_from_its_own_package_needs_no_import(self):
        self.assertIn(('mod1/' + S + 'app/Helper.scala', 'file'), self.to('app/App.scala'))

    def test_names_in_comments_and_strings_are_not_read(self):
        self.assertEqual(self.to('app/Ghost.scala'), set())

    def test_a_relative_import_resolves_from_the_enclosing_package(self):
        self.assertEqual(
            self.to('app/Rel.scala'),
            {('mod2/' + S + 'util/Strings.scala', 'file'), ('mod1/' + S + 'core/Model.scala', 'file')},
        )

    def test_a_package_object_member_is_found_by_its_package(self):
        self.assertEqual(self.to('app/User.scala'), {('mod1/' + S + 'tools/Pk.scala', 'file')})
        self.assertEqual(self.to('tools/UsesCfg.scala'), {('mod1/' + S + 'tools/Pk.scala', 'file')})  # `Cfg` is inside

    def test_scala_three_enum_cases_and_a_wildcard_of_the_enum(self):
        c = self.f['mod1/' + S + 's3/Color.scala']
        self.assertEqual([s['name'] for s in c['symbols']], ['Color', 'Color.Red', 'Color.Green', 'Use', 'Use.f'])
        self.assertEqual(self.to('s3/S3User.scala'), {('mod1/' + S + 's3/Color.scala', 'file')})

    def test_an_import_inside_a_block_is_followed(self):
        self.assertEqual(self.to('app/Blocky.scala'), {('mod1/' + S + 'other/Model.scala', 'file')})

    def test_java_and_scala_files_of_one_build_resolve_each_other(self):
        self.assertEqual(self.to('app/FromJava.scala'), {('mod1/src/main/java/org/acme/core/Jv.java', 'file')})
        jv = {(i['to'], i['kind']) for i in self.f['mod1/src/main/java/org/acme/core/Jv.java']['imports']}
        self.assertEqual(jv, {('mod2/' + S + 'util/Strings.scala', 'file')})

    def test_the_same_name_in_two_files_the_importers_own_module_wins_alone_else_each_is_a_may(self):
        self.assertEqual(self.to('app/NeedsOwnDup.scala'), {('mod1/' + S + 'core/Dup.scala', 'file')})
        three = [i for i in self.f['mod3/' + S + 'app/NeedsDup.scala']['imports']]
        self.assertEqual(
            {(i['to'], i['kind'], i.get('may')) for i in three},
            {('mod1/' + S + 'core/Dup.scala', 'file', True), ('mod2/' + S + 'core/Dup.scala', 'file', True)},
        )

    def test_an_ambiguous_name_is_not_counted_as_unresolved(self):
        sc = self.r.map()['limits']['imports']['Scala']
        self.assertEqual(sc['unresolved'], 0)
        self.assertGreater(sc['resolved'], 8)

    def test_a_hostile_file_is_read_in_bounded_time_and_never_crashes(self):
        r = Repo()
        r.commit(
            {
                'a/Deep.scala': '/*' * 20000 + '\n' + 'class X {' * 5000 + '\n' + '"""' + '\n' + 'x' * 100000 + '\n',
                'a/Long.scala': 'package p\n' + 'import a.{' + 'b, ' * 50000 + '}\n' + 'class ' + 'Y' * 200000 + '\n',
                'a/Bin.scala': b'\x00\xff\xfe class Z \x00',
            }
        )
        start = time.time()
        self.assertEqual(r.run('build')[0], 0)
        self.assertLess(
            time.time() - start, 20
        )  # a wide bound: these files take tenths of a second, a quadratic read minutes

    def test_a_file_with_thousands_of_imports_and_names_is_cut_and_never_crashes(self):
        r = Repo()
        r.commit(
            {
                'a/pom.xml': '<project/>',
                'a/Many.scala': 'package p\n'
                + ''.join('import q.n%d\n' % i for i in range(5000))
                + ''.join('class C%d\n' % i for i in range(1500)),
            }
        )
        self.assertEqual(r.run('build')[0], 0)
        f = [f for a in r.map()['areas'] for f in r.area(a['id'])['files'] if f['path'] == 'a/Many.scala'][0]
        self.assertLessEqual(len(f['imports']), 2000)
        self.assertLessEqual(len(f['symbols']), 600)


if __name__ == '__main__':
    unittest.main()
