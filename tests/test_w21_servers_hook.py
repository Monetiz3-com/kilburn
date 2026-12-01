"""An agent never starts a server; the factory does. The hook refuses the forms that start a server and leave
it running, says what the agent is told instead, and must not refuse the nearest ordinary commands. Through the hook's
own entry (the Claude Code entry point `hook.main`), as the runtime calls it."""

import io
import json
import unittest

import _paths  # noqa: F401

from test_hook import Ctx, bash
from test_w21_agent_servers import publish

from fake import CFG
from helpers import repo_with_origin
from repo_helpers import server
from sfk import agents, hook

REFUSED = (
    'docker run -d redis',
    'docker run --name db -p 5432:5432 -itd postgres',
    'docker compose up -d',
    'docker compose up',
    'docker-compose up -d db',
    'nohup ./start-db.sh > /dev/null 2>&1 &',
    'setsid ./run-server',
    'A=1 B=2 C=3 setsid ./run-server',
    'A+=1 B+=2 C+=3 setsid ./run-server',  # an appending word before the command is skipped like a plain one
    'redis-server & sleep 2 && npm test',
    'pg_ctl start',
    'service postgresql start',
    'systemctl start mysql',
    'sh start-db.sh',
    'sh   ./start-db.sh',
    'docker container run -d redis',
    'docker run --detach=true redis',
    'docker start cache',
    'pg_ctl -D data start',
    'pg_ctl -D data -l pg.log start',
    'npm run serve & echo ok',
    'npm run serve &',
)
ALLOWED = (  # the nearest ordinary commands: a test runner that starts a server inside its own process, and the like
    'npm test',
    'pytest -x tests/test_api.py',
    'python3 -m pytest -q && echo done',
    'make up && make test',
    'docker run --rm -it python:3 python -c "print(1)"',
    'docker run --rm test-image pytest',
    'docker build -t app .',
    'docker compose config',
    'docker compose run --rm tests',
    'docker ps',
    'service --status-all',
    './gradlew test --tests "*ApiTest" 2>&1 | tail -20',
    'cd service && sbt "testOnly *ServerSpec"',
    'npm run build & npm run lint & wait',
    'curl -s localhost:8080/health || echo down',
    "grep -n '&' a.html",
    "awk -F '&' '{print $2}' q.txt",
    "tr '&' '\\n' < q",
    'grep -c "&" a.html',
    "git commit -m '&'",
    'docker run --detach=false --rm test-image pytest',
    'docker start -a tests',
)


def decide(cmd, **env):
    c = Ctx(FACTORY_SERVER_STARTS='sh start-db.sh', **env)
    out, err = io.StringIO(), io.StringIO()
    code = hook.main(stdin=io.StringIO(json.dumps(bash(cmd))), stdout=out, stderr=err, env=c.env)
    return code, out.getvalue() + err.getvalue()


class TheStartCommandsComeFromTheRecipesOnMain(unittest.TestCase):
    def test_a_recipe_on_main_makes_its_start_command_refused_to_an_agent_through_the_real_environment(self):
        tmp, root = repo_with_origin()
        publish(root, db=server('sh ./boot-db.sh --port 5433', 'true'))
        env = agents.safety_env(CFG, 'builder', root, root, tmp / 'run')
        self.assertIn('boot-db.sh', env['FACTORY_SERVER_STARTS'])
        c = Ctx(FACTORY_SERVER_STARTS=env['FACTORY_SERVER_STARTS'])
        for cmd in ('sh ./boot-db.sh --port 5433', 'sh  boot-db.sh --port 5433'):
            out, err = io.StringIO(), io.StringIO()
            code = hook.main(stdin=io.StringIO(json.dumps(bash(cmd))), stdout=out, stderr=err, env=c.env)
            self.assertNotEqual(code, 0, cmd)
            self.assertIn('start command of a server of this project', out.getvalue() + err.getvalue(), cmd)


class AnAgentNeverStartsAServer(unittest.TestCase):
    def test_each_form_that_leaves_a_server_running_is_refused_with_what_to_do_instead(self):
        for cmd in REFUSED:
            code, said = decide(cmd)
            self.assertNotEqual(code, 0, cmd)
            self.assertIn('servers are started by the factory, not by an agent', said, cmd)
            self.assertIn('name the server the task needs in its servers', said, cmd)

    def test_the_nearest_ordinary_commands_still_run(self):
        for cmd in ALLOWED:
            code, said = decide(cmd)
            self.assertEqual(code, 0, '%s was refused: %s' % (cmd, said))

    def test_a_rule_the_project_only_watches_does_not_stop_the_run(self):
        code, said = decide('docker run -d redis', FACTORY_HOOK_RULES=json.dumps({'server': 'observe'}))
        self.assertEqual(code, 0, said)


if __name__ == '__main__':
    unittest.main()
