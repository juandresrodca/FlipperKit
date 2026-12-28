"""Guard that the commands named in the docs exist in the CLI.

``docs/compatibility.md`` told firmware reporters to run ``flipperkit ls``, a
command that has never existed (#20), and earlier passed ``backup``'s
destination as a ``--dest`` option it does not have (#23). Both read fine in
prose review, which is how they shipped. This extracts every
``flipperkit ...`` invocation from the README and the ``docs/`` pages (fenced
blocks and inline code spans) and checks the command and its flags against
the Typer app, so the next invented command fails CI instead of reaching a
reporter.
"""

import re
import shlex
from pathlib import Path

ROOT = Path(__file__).parent.parent
_DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
_CODE_SPAN = re.compile(r"`([^`\n]+)`")
_SHELL_STOP = {"|", "||", "&&", ";", ">", ">>", "2>&1"}


def _snippets(text):
    """Fenced-block lines plus inline code spans: where invocations live."""
    snippets = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            snippets.append(line)
        else:
            snippets.extend(_CODE_SPAN.findall(line))
    return snippets


def _invocations(text):
    """Argument lists following each ``flipperkit`` token in the snippets.

    A bare mention (`` `flipperkit` ``, ``python -m flipperkit ...``,
    ``pip uninstall flipperkit``) yields nothing: only a following command
    word or flag counts as an invocation.
    """
    found = []
    for snippet in _snippets(text):
        try:
            tokens = shlex.split(snippet)
        except ValueError:
            continue
        for index, token in enumerate(tokens):
            if token.rsplit("/", 1)[-1] != "flipperkit":
                continue
            rest = []
            for following in tokens[index + 1:]:
                if following in _SHELL_STOP or following.startswith("#"):
                    break
                rest.append(following)
            if rest and (rest[0].startswith("-") or rest[0].isalpha()):
                found.append(rest)
    return found


def test_documented_commands_exist():
    from typer.main import get_command

    from flipperkit.cli import app

    commands = get_command(app).commands
    problems = []
    checked = 0
    for doc in _DOCS:
        for rest in _invocations(doc.read_text(encoding="utf-8")):
            checked += 1
            if rest[0].startswith("-"):
                if rest[0] != "--help":
                    problems.append(
                        f"{doc.name}: `flipperkit {rest[0]}` is not a top-level option"
                    )
                continue
            name = rest[0]
            command = commands.get(name)
            if command is None:
                problems.append(f"{doc.name}: `flipperkit {name}` is not a command")
                continue
            known = {"--help"}
            for param in command.params:
                known.update(param.opts)
                known.update(param.secondary_opts)
            for token in rest[1:]:
                if token.startswith("-") and token != "-":
                    flag = token.split("=", 1)[0]
                    if flag not in known:
                        problems.append(
                            f"{doc.name}: `flipperkit {name}` has no {flag} option"
                        )
    assert checked > 20, "extraction found almost nothing; docs layout changed?"
    assert not problems, "\n".join(problems)
