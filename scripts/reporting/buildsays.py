"""What set-up says of an sbt build it reads, in plain words and deciding nothing: the sub-project ids it did not
propose as a gate's module because they are not the shape of an sbt id (text from a file a stranger's change can write
is never put into a command), and the build whose sub-projects it cannot see."""

from pathlib import Path

from readers import buildtools


def odd_ids(folder):
    """The plain sentences for each sub-project id the build files in `folder` write that is not the shape of an sbt
    id: such text is never put into a command (an id is read from a file a stranger's change can write), so it is never
    proposed as the gate's `module`."""
    return [
        'The build names a sub-project `%s`, which is not the shape of an sbt project id (letters, digits, dash, '
        "underscore and dot): I did not propose it as the gate's module. Name the module in the settings."
        % i.replace('`', "'")[:60]
        for i, _ in buildtools.sbt_projects(folder)
        if not buildtools.NAME.fullmatch(i)
    ]


def unseen_note(folder):
    """The plain sentence for an sbt build in `folder` that shows no sub-project in the files read and holds no tests of
    its own: its sub-projects may be declared where this does not read (another file, or code), so the gate gets no
    module and every acceptance run would start at the build's root. '' for any other build."""
    own = Path(folder) / 'src/test/scala'
    if (Path(folder) / 'build.sbt').is_file() and not buildtools.sbt_projects(folder) and not own.is_dir():
        return (
            'Sub-projects may be declared where I do not read (I read build.sbt and project/*.sbt and *.scala): if '
            "this build has them, name the gate's module in the settings."
        )
    return ''
