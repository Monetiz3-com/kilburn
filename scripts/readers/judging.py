"""The shape of a spec's judging command: the project's own test command, every word of it as the setting has it, with
only the class, the path and the module filled. The words stay words: `testOnly run` is two commands for sbt, not the
class `run`."""

import re
import shlex

WORD = '\0'  # between the words of a command: a space inside a word is not a second word
SHAPES = {'class': r'[\w.$*]+', 'path': r'[\w./@+-]+'}  # what a class and a path of the judging command may look like


def template(command, launchers, module_form='{}'):
    """The regex of `command` (`acceptance_test_cmd`) as one judging command may be written: `{class}` a class name,
    `{path}` a path, `{launcher}` what starts the tool and `{module}` nothing or a module in the way the tool names
    one. None when the setting cannot be read."""
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    parts = {
        'launcher': '(?:%s)' % '|'.join(re.escape(WORD.join(shlex.split(x))) for x in sorted(launchers) if x.strip()),
        'module': '(?:%s)?' % re.escape(module_form.replace(' ', WORD)).replace(re.escape('{}'), r'[\w./-]+'),
    }
    parts.update((k, '(?:%s)' % v) for k, v in SHAPES.items())
    return re.compile(
        WORD.join(
            ''.join(
                parts.get(x[1:-1], re.escape(x)) if re.fullmatch(r'\{\w+\}', x) else re.escape(x)
                for x in re.split(r'(\{\w+\})', w)
                if x
            )
            for w in words
        )
    )
