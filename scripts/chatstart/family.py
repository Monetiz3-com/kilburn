"""Which tool the chat is, as the chat states it, and what that does to who judges whom. The kit cannot see its chat:
the word is recorded "stated", never measured. It words and records; `family_check` in the core refuses a judge that is
the plan's own family."""

NAMES = {'claude': 'Claude Code', 'codex': 'Codex'}
ALIASES = {'claude': 'claude', 'claude code': 'claude', 'codex': 'codex'}  # the chat's words for itself: all of them
TOOL_PREFIXES = (
    ('claude', 'claude'),
    ('codex', 'codex'),
    ('gpt', 'codex'),
    ('openai', 'codex'),
)  # a model name's start, whole (a name and its version, but not claudex): its tool
CI_MARKERS = (  # a variable the environment of a shared build server sets
    'CI GITHUB_ACTIONS GITHUB_RUN_ID GITLAB_CI JENKINS_URL JENKINS_HOME HUDSON_URL BUILDKITE CIRCLECI '
    'TF_BUILD TRAVIS TEAMCITY_VERSION BITBUCKET_BUILD_NUMBER CODEBUILD_BUILD_ID DRONE APPVEYOR SEMAPHORE '
    'SYSTEM_TEAMFOUNDATIONCOLLECTIONURI CIRRUS_CI CF_BUILD_ID BUDDY WOODPECKER_CI GO_PIPELINE_NAME GO_SERVER_URL '
    'bamboo_buildKey BITRISE_IO HARNESS_BUILD_ID JB_SPACE_EXECUTION_NUMBER GITEA_ACTIONS TASKCLUSTER_ROOT_URL '
    'EAS_BUILD BUILD_BUILDID NETLIFY VERCEL SCREWDRIVER NEVERCODE HEROKU_TEST_RUN_ID'
).split()
REMEDY = (
    'say which tool this chat is: answer the set-up question for it (or give `tool` as claude or codex in the answers '
    'file) and run set-up again so the settings hold it as chat_family; `factory precheck --tool claude` or `--tool '
    'codex` only shows what the kit says of that tool and records nothing; or allow one family on both sides'
)
SHARED = (
    'the kit is not for shared computers: %s is set in the environment, which usually marks a shared build server '
    '(a sign read from the environment, not a measure of who shares this computer)'
)
LOCAL_DEV = ' (if you are inside `netlify dev` or `vercel dev` on your own computer, run the kit from a plain shell)'
NOT_GUARDED = (
    'This chat is not guarded and its words are not an approval: an approval is your own act, made on GitHub or by a '
    'line you type yourself.'
)
STEPS = {
    'claude': [
        "Claude Code reads the kit's skills when it starts: after `factory install`, close this chat and open a new "
        'one in the same folder, so the new skills load.'
    ],
    'codex': [
        "Codex's own sandbox may cut what set-up needs (fetching the kit, `gh`, writes to `.git` and to the records "
        'folder beside the project). Its own options must allow the network and those writes; which option does this '
        'is not yet shown on a real run.',
        'When Codex refuses a command, name that command to the owner and ask; never move the home folder into the '
        'project and never write the records into it. Answer yes once; never choose "always allow" for `gh`, '
        "`git push` or the kit's own command.",
    ],
}


def parse(text):
    """'claude' or 'codex' from the chat's own words, case folded, "I am" allowed in front: exactly one of ALIASES;
    None for anything else ("claudex", "I am not claude", both)."""
    low = ' '.join(str(text or '').casefold().split()).rstrip('.')
    return ALIASES.get(low.removeprefix("i'm ").removeprefix('i am ')) if low else None


def record(answers, text):
    """Put the chat's word into the answers (in memory) as `chat_family`, marked stated; the family, or None."""
    got = parse(text)
    if got:
        answers['chat_family'], answers['chat_family_by'] = got, 'stated'
    return got


def missing(cfg):
    """The sentence doctor says when the settings do not hold the chat's tool (`chat_family`), else ''."""
    return '' if (cfg or {}).get('chat_family') in NAMES else 'chat_family is not set: ' + REMEDY


def tool_of_family(model):
    """'claude' or 'codex' for a `models` entry, by the tool its family names ('' when none)."""
    from sfk import setupstops

    return setupstops.tool_of(model.get('family'))


def other(family):
    return 'codex' if family == 'claude' else 'claude'


def name_of(family):
    """A family's name as set-up says it; one this kit does not know is said as it was given."""
    return NAMES.get(family) or '%s (a tool this kit does not know)' % family


def sentence(chat, builds, reviews):
    """What set-up says of who writes and who judges, true for the tool that is driving: `chat` is the stated family
    (or None); `builds` and `reviews` are the families the runner starts."""
    b, r = name_of(builds), name_of(reviews)
    who = (
        'This chat is %s (stated by the chat, not measured).' % name_of(chat)
        if chat
        else 'Which tool this chat is has not been stated.'
    )
    if builds == reviews:
        judge = (
            'Both sides here are one family (%s): it will write and build and it will review, so it judges its own '
            'work.' % b
        )
    else:
        judge = '%s will write and build and %s will review, so neither judges its own work.' % (b, r)
    if not chat:
        return '%s %s Until it is stated, the plan critique and the plan check have no other family to go to.' % (
            who,
            judge,
        )
    if builds == chat:  # the plan's check runs on the side that builds
        plan = 'The plan is written by %s and its critique and its check are run by %s too: one family does both.' % (
            name_of(chat),
            name_of(chat),
        )
    else:
        plan = 'The plan is written by %s; its critique and its check are run by %s, or you are told they were not.' % (
            name_of(chat),
            name_of(builds),
        )
    return '%s %s %s' % (who, judge, plan)


def lines(chat):
    """What the chat tells the owner at once: its tool, the steps for that tool, and that it is not guarded."""
    if not chat:
        return ['Say which tool you are: run this again with `--tool claude` or `--tool codex`.', NOT_GUARDED]
    return ['chat: %s (stated by the chat, not measured).' % name_of(chat)] + STEPS.get(chat, []) + [NOT_GUARDED]
