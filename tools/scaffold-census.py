#!/usr/bin/env python3
"""Counts the stubs of a C or C++ repository and says, per class and per namespace, what is written.

usage: tools/scaffold-census.py [<root>] [--include <glob>]... [--exclude <glob>]... [--all]
                                [--strict] [--json <file>] [--markdown <file>]

Reads the .c, .h, .cpp, .hpp, .inl and .cc files under <root> (the current directory by
default), except in directories whose name starts with a dot. A glob of --include or
--exclude matches a path relative to <root>, or one of its directories, and its * crosses /
(render/include/stb_*.h, third_party). With an --include, only the files one matches are
read; a file an --exclude matches never is.

A stub is a marker in the code:
  tracked     a call to a macro whose name ends in NOT_IMPLEMENTED (LPL_NOT_IMPLEMENTED,
              KERNEL_NOT_IMPLEMENTED, ...), its string literal being the stub's "what"; or a
              macro whose name ends in _STUB put on a declaration (LPLPLUGIN_STUB("#317 ...")
              void pulse();), its scope being the function it declares. A function may carry
              both.
  untracked   the older forms, listed apart with the exact text found, to be migrated: an
              assertion of false && "..." or !"..." whose text says unimplemented, not
              implemented or TODO; a TODO(#N) or TODO(Repo#N) comment; a call to a macro whose
              name ends in _TODO, such as LPL_TODO. A TODO comment in the same function as
              such an assertion is folded into it, with its issues.
The issues a stub cites are its #N and Repo#N references. By convention its text starts with
one: "#317 map the world position to the nearest actuator", "LplKernel#350 ...".

Comments, string literals, preprocessor lines and the branches #if 0 and #if 1 leave out are
left out of the analysis of scopes. A small brace analyser reads namespace X {, class X {, struct X { and function
definitions, qualified or not (A::B::f(...) {), and gives a stub the qualified name of the
function it stands in, such as lpl::haptic::HapticManager::playAtPosition; a free function
outside any namespace keeps its name alone. A stub outside any function takes the class or
namespace around it, or its file. In doubt (braces that do not balance, a stub in a block that
is none of these), a stub is attached to its file, and the summary says why.

Each class, each namespace, and each file with functions outside any namespace gets a status
from the functions defined in it, a function declared with a _STUB macro counting as defined:
  existe   no stub in it;
  partiel  a stub in it, and a function defined in it without one;
  cible    a stub in it, and no function defined in it without one: every function is a
           stub, or none is defined (a scaffold of declarations only).
A class counts what its body defines and what is defined out of it, with tracked and untracked
stubs alike; a namespace counts everything in it, nested namespaces and classes included.

Outputs:
  --json <file>       the census for a program: totals, stubs, untracked forms and scopes;
  --markdown <file>   the summary: totals, one table per module (a path's first directory), the
                      scopes with a stub, tracked stubs without an issue, forms to migrate, and
                      the stubs attached to their file in doubt;
  without either, the summary goes to stdout.
A scope with no stub is listed only with --all; the totals count every scope.

Limits, since nothing is preprocessed or compiled: a macro is not expanded, so a stub inside a
macro's definition is not seen, and a function a macro defines, NAME(args) {, is named after
the macro and its arguments; every branch of an #if is read, except those #if 0 and #if 1
leave out, and a definition whose head differs between branches unbalances the braces (the
summary names the file); template arguments are dropped from names, so a
specialization counts with its template, and overloads count as one function; a stub in a
lambda belongs to the function around it, and to its file outside any function; using
namespace and aliases are not resolved; a function only declared is not counted unless a
_STUB macro marks it; a TODO(#N) comment counts as a stub of its function, a mere note
included; any macro whose name ends in _STUB or NOT_IMPLEMENTED is taken for a marker.

Exit status: 0 when the census is written, 1 with --strict when a tracked stub cites no issue,
2 on a usage error or a root that is not a directory.
"""

import argparse
import bisect
import datetime
import fnmatch
import json
import os
import pathlib
import re
import subprocess
import sys

EXTENSIONS = {".c", ".h", ".cpp", ".hpp", ".inl", ".cc"}
STATUSES = ("existe", "partiel", "cible")

LEXEMES = re.compile(
    r"""(?P<raw>\b(?:u8|u|U|L)?R"(?P<delimiter>[^()\\\s"]{0,16})\((?P<raw_body>[\s\S]*?)\)(?P=delimiter)")
      | (?P<line_comment>//[^\n]*)
      | (?P<block_comment>/\*[\s\S]*?\*/)
      | (?P<string>(?:\b(?:u8|u|U|L))?"(?:\\[\s\S]|[^"\\\n])*")
      | (?P<character>(?:\b(?:u8|u|U|L))?'(?:\\[\s\S]|[^'\\\n])+')
      | (?P<word>[A-Za-z_]\w*)
      | (?P<number>\.?\d(?:[\w.]|'(?=\w)|[eEpP][+-])*)""",
    re.VERBOSE,
)
NOT_IMPLEMENTED = re.compile(r"\b([A-Z0-9_]*NOT_IMPLEMENTED)\s*\(")
STUB = re.compile(r"\b([A-Z0-9_]*_STUB)\s*\(")
TODO_MACRO = re.compile(r"\b([A-Z][A-Z0-9_]*_TODO)\s*\(")
ASSERTION = re.compile(r"""\b([A-Z][A-Z0-9_]*ASSERT[A-Z0-9_]*|assert)\s*\(\s*(?:(?:false|0)\s*&&\s*"[^"\n]*"|!\s*"[^"\n]*")\s*\)""")
ASSERTION_TEXT = re.compile(r"unimplemented|not implemented|\bTODO\b", re.IGNORECASE)
TODO_COMMENT = re.compile(r"\bTODO\s*\(\s*(?:[A-Za-z][\w.-]*)?#\d+\s*\)")
ISSUE = re.compile(r"(?<![\w#&/])((?:[A-Za-z][\w.-]*)?#\d+)\b")

ACCESS_LABEL = re.compile(r"\b(?:public|private|protected)\s*:(?!:)")
ATTRIBUTE_START = re.compile(r"\[\[|\b(?:__attribute__|__declspec|alignas|_Alignas)\s*\(")
TEMPLATE_PREFIX = re.compile(r"\s*(?:export\s+)?template\s*<")
NAMESPACE_HEAD = re.compile(r"(?:^|[\s;)])(?:inline\s+)?namespace\b([\w:\s]*)$")
LINKAGE_HEAD = re.compile(r"""^extern\s*"[^"]*"$""")
CLASS_KEYWORD = re.compile(r"\b(?:class|struct|union)\b")
CLASS_REST = re.compile(
    r"\s*(?:[A-Za-z_]\w*\s+)*?(?P<name>(?:[A-Za-z_]\w*\s*::\s*)*[A-Za-z_]\w*)?\s*(?:<.*>)?\s*(?:final\b)?\s*(?::(?!:).*)?$",
    re.S,
)
HEAD_TOKENS = re.compile(r"->|<=>|<<=|>>=|<<|>>|==|!=|<=|>=|[()<>\[\]=]")
TRAILING_NAME = re.compile(r"((?:[A-Za-z_]\w*\s*::\s*)*~?[A-Za-z_]\w*)\s*$")
TRAILING_QUALIFIER = re.compile(r"((?:[A-Za-z_]\w*\s*::\s*)*)$")
TRAILING_IDENTIFIER = re.compile(r"(~?[A-Za-z_]\w*)\s*$")
TEMPLATE_ARGUMENTS = re.compile(r"<[^<>()]*>")
MACRO_NAME = re.compile(r"[A-Z][A-Z0-9_]*$")
SKIPPED_CALLS = {"decltype", "alignas", "_Alignas", "__attribute__", "__declspec", "noexcept", "throw", "requires",
                 "sizeof", "alignof", "_Alignof", "typeof", "__typeof__", "static_assert", "_Static_assert", "asm",
                 "__asm__"}
STATEMENTS = {"if", "for", "while", "switch", "catch", "return", "do", "else", "case", "using", "typedef"}
DECLARATION_LEVEL = {"file", "namespace", "class", "linkage"}


class Frame:
    """A braced block: its kind, where it stands, and the qualified name it gives what is inside."""

    __slots__ = ("kind", "start", "end", "parent", "components", "function")

    def __init__(self, kind, start, parent, components, function=None):
        self.kind = kind
        self.start = start
        self.end = None
        self.parent = parent
        self.components = components
        self.function = function


class Function:
    """A function defined, or declared with a _STUB macro: its qualified name and the scope that owns it."""

    __slots__ = ("components", "owner", "owner_kind", "file")

    def __init__(self, components, owner, owner_kind, file):
        self.components = components
        self.owner = owner
        self.owner_kind = owner_kind
        self.file = file

    def scope_name(self):
        return "::".join(self.components)

    def key(self):
        owner = self.file if self.owner_kind == "file" else "::".join(self.owner)
        return f"{owner}\0{self.components[-1]}"


class Marker:
    """A stub found in a file, with the function or the scope it belongs to.

    Its variety is macro (a NOT_IMPLEMENTED call) or stub (a _STUB declaration), both tracked,
    or assertion, comment or todo, the untracked forms.
    """

    __slots__ = ("variety", "file", "offset", "line", "macro", "form", "what", "issues", "function", "scope",
                 "scope_kind", "owner", "doubt")

    def __init__(self, variety, file, offset, line, macro=None, form=None, what="", issues=None):
        self.variety = variety
        self.file = file
        self.offset = offset
        self.line = line
        self.macro = macro
        self.form = form
        self.what = what
        self.issues = issues or []
        self.function = None
        self.scope = None
        self.scope_kind = None
        self.owner = None
        self.doubt = None

    @property
    def tracked(self):
        return self.variety in ("macro", "stub")


def blank(text):
    return re.sub(r"[^\n]", " ", text)


def clean(text):
    """Blanks comments and the contents of literals, keeping every offset and newline in place."""
    pieces = []
    comments = []
    strings = []
    last = 0
    for match in LEXEMES.finditer(text):
        kind = "raw" if match.group("raw") is not None else match.lastgroup
        if kind in ("word", "number"):
            continue
        start, end = match.span()
        pieces.append(text[last:start])
        if kind in ("line_comment", "block_comment"):
            comments.append((start, end))
            pieces.append(blank(text[start:end]))
        elif kind == "raw":
            body_start, body_end = match.span("raw_body")
            strings.append((body_start, body_end))
            pieces.append(text[start:body_start] + blank(text[body_start:body_end]) + text[body_end:end])
        else:
            opening = text.index(text[end - 1], start) + 1
            strings.append((opening, end - 1))
            pieces.append(text[start:opening] + blank(text[opening:end - 1]) + text[end - 1])
        last = end
    pieces.append(text[last:])
    return "".join(pieces), comments, strings


def strip_preprocessor(cleaned):
    """Blanks the preprocessor's lines and the branches #if 0 and #if 1 leave out; returns the dead lines too."""
    lines = cleaned.split("\n")
    dead_lines = set()
    stack = []
    dead = False
    continuing = False
    for number, line in enumerate(lines):
        stripped = line.strip()
        if continuing or stripped.startswith("#"):
            directive = stripped[1:].split(None, 1) if not continuing else []
            continuing = line.rstrip().endswith("\\")
            lines[number] = blank(line)
            if not directive:
                continue
            keyword = directive[0]
            condition = " ".join(directive[1:]).strip().rstrip("\\").strip()
            if keyword in ("if", "ifdef", "ifndef"):
                state = "unknown"
                if keyword == "if" and condition in ("0", "false"):
                    state = "zero"
                elif keyword == "if" and condition in ("1", "true"):
                    state = "one"
                stack.append([dead, state])
                dead = dead or state == "zero"
            elif keyword in ("elif", "elifdef", "elifndef", "else") and stack:
                outer, state = stack[-1]
                if state == "zero":
                    stack[-1][1] = "unknown"
                    dead = outer
                elif state == "one":
                    dead = True
                else:
                    dead = outer
            elif keyword == "endif" and stack:
                dead = stack.pop()[0]
            continue
        if dead:
            lines[number] = blank(line)
            dead_lines.add(number + 1)
    return "\n".join(lines), dead_lines


def matching(text, opening_index, opening="(", closing=")"):
    depth = 0
    for index in range(opening_index, len(text)):
        character = text[index]
        if character == opening:
            depth += 1
        elif character == closing:
            depth -= 1
            if depth == 0:
                return index
    return -1


def after_unclosed_parenthesis(header):
    opened = []
    for match in re.finditer(r"[()]", header):
        if match.group() == "(":
            opened.append(match.start())
        elif opened:
            opened.pop()
    return header[opened[-1] + 1:] if opened else header


def strip_attributes(header):
    while True:
        match = ATTRIBUTE_START.search(header)
        if match is None:
            return header
        if match.group() == "[[":
            end = header.find("]]", match.end())
            end = len(header) if end < 0 else end + 2
        else:
            close = matching(header, match.end() - 1)
            end = len(header) if close < 0 else close + 1
        header = header[:match.start()] + " " + header[end:]


def strip_template_prefixes(header):
    while True:
        match = TEMPLATE_PREFIX.match(header)
        if match is None:
            return header
        depth = 0
        parentheses = 0
        end = None
        for index in range(match.end() - 1, len(header)):
            character = header[index]
            if character == "(":
                parentheses += 1
            elif character == ")":
                parentheses -= 1
            elif parentheses == 0 and character == "<":
                depth += 1
            elif parentheses == 0 and character == ">" and header[index - 1] != "-":
                depth -= 1
                if depth == 0:
                    end = index
                    break
        if end is None:
            return header
        header = header[end + 1:]


def top_level_groups(head):
    """The parenthesised groups outside any <...>, [...] or (...), and where the first such = stands."""
    groups = []
    equals = None
    parentheses = angles = squares = 0
    opened = None
    for match in HEAD_TOKENS.finditer(head):
        token = match.group()
        index = match.start()
        if token == "(":
            if parentheses == 0 and angles == 0 and squares == 0:
                opened = index
            parentheses += 1
        elif token == ")":
            parentheses = max(0, parentheses - 1)
            if parentheses == 0 and opened is not None:
                groups.append((opened, index))
                opened = None
        elif parentheses:
            continue
        elif token == "<":
            angles += 1
        elif token == ">":
            angles = max(0, angles - 1)
        elif token == ">>":
            angles = max(0, angles - 2)
        elif token == "[":
            squares += 1
        elif token == "]":
            squares = max(0, squares - 1)
        elif token == "=" and angles == 0 and squares == 0 and equals is None:
            equals = index
    return groups, equals


def has_top_level_colon(text):
    depth = 0
    for index, character in enumerate(text):
        if character in "([{":
            depth += 1
        elif character in ")]}":
            depth -= 1
        elif character == ":" and depth == 0:
            if text[index - 1:index] != ":" and text[index + 1:index + 2] != ":":
                return True
    return False


def split_name(name):
    return [part for part in re.split(r"\s*::\s*", name.strip()) if part]


def function_head(head):
    """Reads a function's head: the components of its declarator, and the text after its parameters, or None."""
    operator = re.search(r"\boperator\b", head)
    if operator is not None:
        rest = head[operator.end():]
        empty_call = re.match(r"\s*\(\s*\)", rest)
        search_from = operator.end() + (empty_call.end() if empty_call else 0)
        opened = head.find("(", search_from)
        if opened < 0:
            return None
        symbol = "()" if empty_call else " ".join(head[operator.end():opened].split())
        closed = matching(head, opened)
        qualifier = TRAILING_QUALIFIER.search(TEMPLATE_ARGUMENTS.sub("", head[:operator.start()]))
        name = "operator" + (symbol if not symbol[:1].isalnum() and symbol[:1] != "_" else " " + symbol)
        return split_name(qualifier.group(1)) + [name], head[closed + 1:] if closed >= 0 else ""
    groups, equals = top_level_groups(head)
    candidates = []
    for opened, closed in groups:
        identifier = TRAILING_IDENTIFIER.search(head[:opened])
        if identifier is None or identifier.group(1) in SKIPPED_CALLS:
            continue
        candidates.append((identifier.group(1), opened, closed))
    if not candidates or candidates[0][0] in STATEMENTS:
        return None
    ordinary = [candidate for candidate in candidates if not MACRO_NAME.match(candidate[0])]
    identifier, opened, closed = ordinary[0] if ordinary else candidates[-1]
    if equals is not None and equals < opened:
        return None
    if not ordinary:
        arguments = " ".join(head[opened + 1:closed].split())
        return [f"{identifier}({arguments})"], head[closed + 1:]
    before = head[:opened]
    while True:
        shorter = TEMPLATE_ARGUMENTS.sub("", before)
        if shorter == before:
            break
        before = shorter
    name = TRAILING_NAME.search(before)
    if name is None:
        return None
    return split_name(name.group(1)), head[closed + 1:]


def classify(header):
    """Says what a { at the level of declarations opens: a namespace, a class, a linkage block, a function or other."""
    head = ACCESS_LABEL.split(header)[-1]
    head = after_unclosed_parenthesis(head)
    head = " ".join(strip_attributes(head).split())
    head = strip_template_prefixes(head).strip()
    namespace = NAMESPACE_HEAD.search(head)
    if namespace is not None:
        return "namespace", split_name(re.sub(r"\binline\b", " ", namespace.group(1))), None
    if LINKAGE_HEAD.match(head):
        return "linkage", [], None
    if re.search(r"\benum\b", head) and "(" not in head:
        return "other", [], None
    for keyword in CLASS_KEYWORD.finditer(head):
        rest = CLASS_REST.match(head, keyword.end())
        if rest is not None:
            name = rest.group("name")
            return "class", split_name(name) if name else ["(anonymous)"], None
    function = function_head(head)
    if function is not None:
        components, after = function
        return "function", components, has_top_level_colon(after)
    return "other", [], None


def enclosing(frame):
    """The nearest namespace, class or file frame around a frame."""
    while frame is not None and frame.kind not in ("namespace", "class", "file"):
        frame = frame.parent
    return frame


def make_function(components, parent, file):
    around = enclosing(parent)
    prefix = around.components if around is not None else []
    if len(components) > 1:
        return Function(prefix + components, prefix + components[:-1], "resolve", file)
    if around is not None and around.kind == "class":
        return Function(prefix + components, prefix, "class", file)
    if around is not None and around.kind == "namespace" and prefix:
        return Function(prefix + components, prefix, "namespace", file)
    return Function(components, [], "file", file)


def scan(cleaned, file):
    """Follows the braces of a cleaned file; returns its meaningful frames, its namespaces and classes, and whether they balance."""
    root = Frame("file", 0, None, [])
    root.end = len(cleaned)
    stack = [root]
    frames = [root]
    namespaces = set()
    classes = set()
    balanced = True
    header_start = 0
    for match in re.finditer(r"[{};]", cleaned):
        character = match.group()
        position = match.start()
        top = stack[-1]
        if character == "{":
            if top.kind in DECLARATION_LEVEL:
                header = cleaned[header_start:position]
                kind, components, initialised = classify(header)
                if kind == "namespace":
                    frame = Frame("namespace", position, top, top.components + components)
                    for size in range(len(top.components) + 1, len(frame.components) + 1):
                        namespaces.add("::".join(frame.components[:size]))
                elif kind == "class":
                    frame = Frame("class", position, top, top.components + components)
                    classes.add("::".join(frame.components))
                elif kind == "function":
                    before = header.rstrip()[-1:]
                    if initialised and (before.isalnum() or before in "_>"):
                        frame = Frame("init", position, top, top.components)
                    else:
                        frame = Frame("function", position, top, top.components, make_function(components, top, file))
                else:
                    frame = Frame(kind, position, top, top.components)
                frames.append(frame)
            else:
                frame = Frame("block", position, top, top.components, top.function)
            stack.append(frame)
            if frame.kind != "init":
                header_start = position + 1
        elif character == "}":
            if len(stack) == 1:
                balanced = False
                continue
            frame = stack.pop()
            frame.end = position
            if frame.kind != "init" and stack[-1].kind in DECLARATION_LEVEL:
                header_start = position + 1
        elif top.kind in DECLARATION_LEVEL:
            header_start = position + 1
    if len(stack) > 1:
        balanced = False
        for frame in stack[1:]:
            frame.end = len(cleaned)
    return frames, namespaces, classes, balanced


def innermost(frames, offset):
    found = frames[0]
    for frame in frames[1:]:
        if frame.start < offset < frame.end and frame.start >= found.start:
            found = frame
    return found


def issues_in(text):
    found = []
    for match in ISSUE.finditer(text):
        if match.group(1) not in found:
            found.append(match.group(1))
    return found


def literal_text(text, strings, start, end):
    """The contents of the string literals between two offsets, joined, or the text itself when there is none."""
    inside = [text[first:last] for first, last in strings if start <= first and last <= end]
    return "".join(inside) if inside else " ".join(text[start:end].split())


def analyse(path, relative):
    text = path.read_text(encoding="utf-8", errors="replace")
    cleaned, comments, strings = clean(text)
    cleaned, dead_lines = strip_preprocessor(cleaned)
    newlines = [match.start() for match in re.finditer("\n", text)]

    def line_of(offset):
        return bisect.bisect_left(newlines, offset) + 1

    frames, namespaces, classes, balanced = scan(cleaned, relative)
    functions = [frame.function for frame in frames if frame.kind == "function"]
    markers = []

    for variety, pattern in (("macro", NOT_IMPLEMENTED), ("stub", STUB)):
        for match in pattern.finditer(cleaned):
            opened = match.end() - 1
            closed = matching(cleaned, opened)
            if closed < 0:
                continue
            what = literal_text(text, strings, opened + 1, closed)
            marker = Marker(variety, relative, match.start(), line_of(match.start()), macro=match.group(1), what=what,
                            issues=issues_in(what))
            frame = innermost(frames, match.start())
            if variety == "stub" and balanced and frame.kind in DECLARATION_LEVEL:
                declaration = re.compile(r"[^;{}]*").match(cleaned, closed + 1).group()
                head = function_head(" ".join(strip_attributes(declaration).split()))
                if head is not None:
                    marker.function = make_function(head[0], frame, relative)
                    functions.append(marker.function)
            markers.append(marker)

    for match in ASSERTION.finditer(cleaned):
        said = literal_text(text, strings, match.start(), match.end())
        if ASSERTION_TEXT.search(said):
            form = text[match.start():match.end()]
            markers.append(Marker("assertion", relative, match.start(), line_of(match.start()), form=form,
                                  issues=issues_in(said)))
    for match in TODO_MACRO.finditer(cleaned):
        closed = matching(cleaned, match.end() - 1)
        if closed >= 0:
            said = literal_text(text, strings, match.end(), closed)
            markers.append(Marker("todo", relative, match.start(), line_of(match.start()),
                                  form=text[match.start():closed + 1], issues=issues_in(said)))
    for start, end in comments:
        if line_of(start) in dead_lines:
            continue
        for match in TODO_COMMENT.finditer(text, start, end):
            form = text[match.start():match.end()]
            markers.append(Marker("comment", relative, match.start(), line_of(match.start()), form=form,
                                  issues=issues_in(form)))

    doubts = []
    if not balanced:
        doubts.append("its braces do not balance as read: an #if branch, a macro or the file itself opens or closes one")
    for marker in markers:
        frame = innermost(frames, marker.offset)
        if not balanced:
            marker.doubt = doubts[0]
        elif marker.function is not None:
            pass
        elif frame.kind == "function":
            marker.function = frame.function
        elif frame.kind in DECLARATION_LEVEL:
            if marker.variety == "stub":
                marker.doubt = "the function a _STUB macro declares could not be read"
            else:
                around = enclosing(frame)
                if around.components:
                    marker.scope, marker.scope_kind = "::".join(around.components), around.kind
        else:
            marker.doubt = "it stands in a block that is neither a function, a class nor a namespace"
        if marker.doubt is not None:
            marker.function = None
            if marker.doubt not in doubts:
                doubts.append(marker.doubt)
        if marker.function is None and marker.scope is None:
            marker.scope, marker.scope_kind = relative, "file"
    fold_todo_comments(markers)
    return functions, markers, namespaces, classes, doubts


def fold_todo_comments(markers):
    """Folds a TODO comment into the untracked assertion of the same function, which takes its issues."""
    assertions = [marker for marker in markers if marker.variety == "assertion" and marker.function is not None]
    for comment in [marker for marker in markers if marker.variety == "comment" and marker.function is not None]:
        same = [marker for marker in assertions if marker.function is comment.function]
        if not same:
            continue
        after = [marker for marker in same if marker.line >= comment.line]
        target = after[0] if after else same[-1]
        for issue in comment.issues:
            if issue not in target.issues:
                target.issues.append(issue)
        markers.remove(comment)


def selected(relative, includes, excludes):
    parts = relative.split("/")
    candidates = ["/".join(parts[:size]) for size in range(1, len(parts) + 1)]

    def matches(patterns):
        return any(fnmatch.fnmatchcase(candidate, pattern) for pattern in patterns for candidate in candidates)

    return (not includes or matches(includes)) and not matches(excludes)


def sources(root, includes, excludes):
    for directory, subdirectories, names in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if not name.startswith("."))
        for name in sorted(names):
            path = pathlib.Path(directory) / name
            if path.suffix not in EXTENSIONS or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            if selected(relative, includes, excludes):
                yield path, relative


def census(root, includes, excludes):
    functions = {}
    markers = []
    namespaces = set()
    classes = set()
    doubts = {}
    for path, relative in sources(root, includes, excludes):
        found, file_markers, file_namespaces, file_classes, file_doubts = analyse(path, relative)
        for function in found:
            functions.setdefault(function.key(), function)
        markers.extend(file_markers)
        namespaces |= file_namespaces
        classes |= file_classes
        if file_doubts:
            doubts[relative] = file_doubts

    def owner_of(function):
        if function.owner_kind == "file":
            return function.file, "file"
        name = "::".join(function.owner)
        if function.owner_kind == "resolve":
            return name, "namespace" if name in namespaces else "class"
        return name, function.owner_kind

    def ancestors(name, kind):
        if kind == "file":
            return []
        parts = name.split("::")
        return ["::".join(parts[:size]) for size in range(len(parts) - 1, 0, -1) if "::".join(parts[:size]) in namespaces]

    scopes = {}

    def scope(name, kind):
        return scopes.setdefault(name, {"kind": kind, "functions": set(), "stubbed": set(), "markers": 0})

    for name in namespaces:
        scope(name, "namespace")
    for name in classes - namespaces:
        if "(anonymous)" not in name:
            scope(name, "class")
    for key, function in functions.items():
        name, kind = owner_of(function)
        for target in [name] + ancestors(name, kind):
            scope(target, kind if target == name else "namespace")["functions"].add(key)
    for marker in markers:
        if marker.function is not None:
            name, kind = owner_of(marker.function)
            for target in [name] + ancestors(name, kind):
                entry = scope(target, kind if target == name else "namespace")
                entry["stubbed"].add(marker.function.key())
                entry["markers"] += 1
        else:
            for target in [marker.scope] + ancestors(marker.scope, marker.scope_kind):
                scope(target, marker.scope_kind if target == marker.scope else "namespace")["markers"] += 1

    for entry in scopes.values():
        if entry["markers"] == 0:
            entry["status"] = "existe"
        elif len(entry["stubbed"]) == len(entry["functions"]):
            entry["status"] = "cible"
        else:
            entry["status"] = "partiel"
    for marker in markers:
        if marker.function is not None:
            marker.scope = marker.function.scope_name()
            marker.owner = owner_of(marker.function)[0]
        else:
            marker.owner = marker.scope
    return markers, scopes, doubts


def commit_of(root):
    try:
        result = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                check=False)
    except OSError:
        return None
    return (result.stdout.strip() or None) if result.returncode == 0 else None


def generated_at():
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    moment = (datetime.datetime.fromtimestamp(int(epoch), datetime.timezone.utc) if epoch and epoch.isdigit()
              else datetime.datetime.now(datetime.timezone.utc))
    return moment.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def document(root, markers, scopes, every):
    tracked = sorted((marker for marker in markers if marker.tracked), key=lambda marker: (marker.file, marker.line))
    untracked = sorted((marker for marker in markers if not marker.tracked), key=lambda marker: (marker.file, marker.line))
    counts = {status: sum(1 for entry in scopes.values() if entry["status"] == status) for status in STATUSES}
    listed = {name: entry for name, entry in scopes.items() if every or entry["markers"]}
    return {
        "repo": root.name,
        "commit": commit_of(root),
        "generated": generated_at(),
        "totals": {
            "tracked": len(tracked),
            "untracked": len(untracked),
            "without_issue": sum(1 for marker in tracked if not marker.issues),
            "scopes": counts,
        },
        "stubs": [{"file": marker.file, "line": marker.line, "macro": marker.macro, "scope": marker.scope,
                   "what": marker.what, "issues": marker.issues} for marker in tracked],
        "untracked": [{"file": marker.file, "line": marker.line, "form": marker.form, "scope": marker.scope,
                       "issues": marker.issues} for marker in untracked],
        "scopes": {name: {"kind": entry["kind"], "functions": len(entry["functions"]), "stubbed": len(entry["stubbed"]),
                          "status": entry["status"]} for name, entry in sorted(listed.items())},
    }


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def code(text):
    return f"`{cell(text)}`" if text else ""


def summary(result, markers, scopes, doubts):
    totals = result["totals"]
    lines = [f"# Scaffold census of {result['repo']}", ""]
    lines.append(f"At commit {result['commit'] or '(not a git repository)'}, generated {result['generated']}.")
    lines += ["", "| Tracked stubs | Untracked forms | Tracked without an issue | Scopes cible | partiel | existe |",
              "|---:|---:|---:|---:|---:|---:|",
              f"| {totals['tracked']} | {totals['untracked']} | {totals['without_issue']} | {totals['scopes']['cible']} "
              f"| {totals['scopes']['partiel']} | {totals['scopes']['existe']} |", ""]

    def owner_status(marker):
        entry = scopes[marker.owner]
        return f"{code(marker.owner)} {entry['status']} ({len(entry['stubbed'])}/{len(entry['functions'])})"

    modules = {}
    for marker in sorted(markers, key=lambda marker: (marker.file, marker.line)):
        module = marker.file.split("/", 1)[0] if "/" in marker.file else "(root)"
        modules.setdefault(module, []).append(marker)
    lines.append("## By module")
    if not modules:
        lines += ["", "No stub."]
    for module, found in sorted(modules.items()):
        lines += ["", f"### {module}", "", "| Where | Marker | Scope | Owner, stubbed/functions | Issues | What |",
                  "|---|---|---|---|---|---|"]
        for marker in found:
            label = code(marker.macro) if marker.tracked else f"{code(marker.form)} (untracked)"
            lines.append(f"| {cell(marker.file)}:{marker.line} | {label} | {code(marker.scope)} | {owner_status(marker)} "
                         f"| {cell(', '.join(marker.issues) or 'none')} | {cell(marker.what)} |")

    lines += ["", "## Scopes", ""]
    if result["scopes"]:
        lines += ["| Scope | Kind | Functions | Stubbed | Status |", "|---|---|---:|---:|---|"]
        for name, entry in result["scopes"].items():
            lines.append(f"| {code(name)} | {entry['kind']} | {entry['functions']} | {entry['stubbed']} | {entry['status']} |")
    else:
        lines.append("No scope listed.")

    lines += ["", "## Tracked stubs without an issue", ""]
    without = [stub for stub in result["stubs"] if not stub["issues"]]
    lines += [f"- {cell(stub['file'])}:{stub['line']} {code(stub['macro'])} in {code(stub['scope'])}: {cell(stub['what'])}"
              for stub in without] or ["None."]

    lines += ["", "## Forms to migrate", ""]
    lines += [f"- {cell(form['file'])}:{form['line']} {code(form['form'])} in {code(form['scope'])}, "
              f"{'issues ' + ', '.join(form['issues']) if form['issues'] else 'no issue'}" for form in result["untracked"]] or ["None."]

    if doubts:
        lines += ["", "## Attached to their file", ""]
        for file, reasons in sorted(doubts.items()):
            lines.append(f"- {cell(file)}: {cell('; '.join(reasons))}")
    return "\n".join(lines) + "\n"


def write(path, content):
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--include", action="append", default=[])
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json")
    parser.add_argument("--markdown")
    parser.add_argument("-h", "--help", action="store_true")
    arguments, unknown = parser.parse_known_args()
    if arguments.help:
        print(__doc__)
        return 0
    if unknown:
        print(__doc__, file=sys.stderr)
        return 2
    root = pathlib.Path(arguments.root).resolve()
    if not root.is_dir():
        print(f"scaffold-census: {arguments.root}: not a directory", file=sys.stderr)
        return 2

    markers, scopes, doubts = census(root, arguments.include, arguments.exclude)
    result = document(root, markers, scopes, arguments.all)
    text = summary(result, markers, scopes, doubts)
    if arguments.json:
        write(arguments.json, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    if arguments.markdown:
        write(arguments.markdown, text)
    totals = result["totals"]
    if arguments.json or arguments.markdown:
        print(f"{result['repo']}: {totals['tracked']} tracked, {totals['untracked']} untracked, "
              f"{totals['without_issue']} tracked without an issue; scopes {totals['scopes']['cible']} cible, "
              f"{totals['scopes']['partiel']} partiel, {totals['scopes']['existe']} existe")
        for file, reasons in sorted(doubts.items()):
            print(f"{file}: stubs attached to the file, {'; '.join(reasons)}")
    else:
        sys.stdout.write(text)
    if arguments.strict and totals["without_issue"]:
        for stub in result["stubs"]:
            if not stub["issues"]:
                print(f"scaffold-census: {stub['file']}:{stub['line']}: {stub['macro']} cites no issue: {stub['what']}",
                      file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
