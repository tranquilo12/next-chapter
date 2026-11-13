"""Check that each PDF header defines the LaTeX names that the Lua filters emit.

The regular header and the tagged header must both define every command and
environment that a filter writes. A missing name stops the build of each document
that uses that feature, and only in one profile. This check finds a missing name
before a build.

Usage: python scripts/check_header_macros.py
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADERS = ("pandoc/pdf-header.tex", "pandoc/pdf-header-accessible.tex")
DEFINE = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand|DeclareRobustCommand|def|gdef|"
    r"edef|let|NewDocumentCommand|newlength|newsavebox|newcounter|newcount|newbox|"
    r"newtoks|newdimen|newskip)\*?\s*\{?\\([A-Za-z@]+)"
)
# LaTeX defines these. A header can change them, but it does not need to.
KERNEL = {"section"}
# latex-table-layout.lua writes these only when the profile is not tagged.
NOT_EMITTED = {
    "pandoc/pdf-header-accessible.tex": {"nctablebox", "ncplacerotatedtable"},
}
ENVIRONMENT = re.compile(
    r"\\(?:newenvironment|renewenvironment|newtcolorbox|NewDocumentEnvironment)"
    r"\s*\{([A-Za-z@*]+)\}"
)


def emitted():
    """Return the names that some filter writes, with the filters that write them."""
    commands, environments = {}, {}
    for lua in sorted((ROOT / "pandoc").glob("*.lua")):
        text = lua.read_text()
        for name in re.findall(r"\\\\([A-Za-z@]+)", text):
            commands.setdefault(name, set()).add(lua.name)
        for name in re.findall(r"\\\\begin\{([A-Za-z@*]+)\}", text):
            environments.setdefault(name, set()).add(lua.name)
        # A filter can select an environment name in code: short and "a" or "b".
        for pair in re.findall(r'and\s+"([A-Za-z]+)"\s+or\s+"([A-Za-z]+)"', text):
            for name in pair:
                environments.setdefault(name, set()).add(lua.name)
    return commands, environments


def compose_header(path):
    path = Path(path)
    shared = path.parent / "header/shared.tex"
    pattern = r"^% NC BLOCK ([\w_]+)\n(.*?)^% NC END \1\n"
    blocks = {}
    contents = shared.read_text()
    inline = r"^% NC INLINE ([\w_]+)\n(.*?)\n% NC END \1\n"
    for expression in (pattern, inline):
        for match in re.finditer(expression, contents, re.M | re.S):
            name, body = match.groups()
            if name in blocks:
                raise ValueError(f"duplicate header block: {name}")
            blocks[name] = body

    def expand(match):
        name = match.group(1)
        if name not in blocks:
            raise ValueError(f"missing header block: {name}")
        return blocks[name]

    text = re.sub(r"^% NC INCLUDE ([\w_]+)\n", expand, path.read_text(), flags=re.M)
    return re.sub(r"@NC\(([\w_]+)\)@", expand, text)


def defined(path):
    text = compose_header(ROOT / path)
    names = set(DEFINE.findall(text))
    for flag in re.findall(r"\\newif\s*\\if([A-Za-z@]+)", text):
        names |= {"if" + flag, flag + "true", flag + "false"}
    return names, set(ENVIRONMENT.findall(text))


def main():
    commands, environments = emitted()
    headers = {path: defined(path) for path in HEADERS}
    # Only names that some header defines are next-chapter names. The others come
    # from LaTeX packages that both profiles load.
    own_commands = set().union(*(names for names, _ in headers.values())) - KERNEL
    own_environments = set().union(*(envs for _, envs in headers.values()))
    problems = []
    for path, (names, envs) in headers.items():
        for name in sorted(set(commands) & own_commands - names - NOT_EMITTED.get(path, set())):
            problems.append(f"{path}: \\{name} is not defined ({', '.join(sorted(commands[name]))})")
        for name in sorted(set(environments) & own_environments - envs):
            problems.append(
                f"{path}: environment {name} is not defined ({', '.join(sorted(environments[name]))})"
            )
    for line in problems:
        print(line)
    print(f"{len(HEADERS)} headers, {len(commands)} commands, {len(environments)} environments, "
          f"{len(problems)} problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
