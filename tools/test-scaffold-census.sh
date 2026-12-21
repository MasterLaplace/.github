#!/usr/bin/env bash
set -uo pipefail

usage() {
    cat <<'EOF'
Usage: test-scaffold-census.sh

Tests tools/scaffold-census.py on C and C++ fixtures it writes: a class whose every function
is a stub, a partial class, a complete one, nested namespaces, free C functions, a stub
citing no issue, an LPL_ASSERT(false && "unimplemented") with its TODO(#N) comment, a
_STUB declaration on a function that also calls NOT_IMPLEMENTED, a declarations-only
header, an #if 0 block, a file whose braces do not balance, and comments and literals
holding fake braces and fake stubs. Checks the statuses, the scopes, the issues, --strict,
--include and --exclude, the usage errors, and that the JSON parses in the documented form.
Prints one PASS or FAIL line per check, then ALL PASS or the number of failures.
EOF
}

[ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ] && { usage; exit 0; }

here="$(cd "$(dirname "$0")/.." && pwd)"
census="$here/tools/scaffold-census.py"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
failures=0
checks=0

record() {
    checks=$((checks + 1))
    if [ "$1" -eq 0 ]; then echo "PASS  $2"; else echo "FAIL  $2"; failures=$((failures + 1)); fi
}

query() {
    python3 -I -c 'import json, sys
d = json.load(open(sys.argv[1]))
value = eval(sys.argv[2])
print(" ".join(map(str, value)) if isinstance(value, tuple) else value)' "$1" "$2" 2>&1
}

expect_value() {
    local label="$1" expected="$2" got
    got="$(query "$json" "$3")"
    if [ "$got" = "$expected" ]; then record 0 "$label"; else record 1 "$label: expected $expected, got $got"; fi
}

repo="$work/Fixture"
mkdir -p "$repo/haptic/include/lpl/haptic" "$repo/haptic/src" "$repo/kernel" "$repo/pack/include/lpl/pack" "$repo/.hidden"

cat > "$repo/haptic/include/lpl/haptic/Pulse.hpp" <<'EOF'
#pragma once

namespace lpl::haptic {

class Stubbed
{
public:
    Stubbed();
    void first();
    LPLPLUGIN_STUB("LplKernel#350 a function declared before it is written") int second(int value) const;
    LPLPLUGIN_STUB("#320 a third one, declared only") void third();

private:
    int _count;
};

class Partial
{
public:
    int written() const { return 1; }
    void unwritten();
};

class Complete
{
public:
    Complete() : _value{0} {}
    int value() const { return _value; }
    const char *raw() const;
    int big() const;

private:
    int _value;
};

} // namespace lpl::haptic
EOF

cat > "$repo/haptic/src/Pulse.cpp" <<'EOF'
#include <lpl/haptic/Pulse.hpp>

namespace lpl::haptic {

void Stubbed::first()
{
    // A comment with a fake brace { and a fake call LPL_NOT_IMPLEMENTED("#999 in a comment")
    LPL_NOT_IMPLEMENTED("#317 map the world position to the nearest actuator");
}

int Stubbed::second(int /*value*/) const
{
    const char *brace = "} a fake brace and a fake LPL_NOT_IMPLEMENTED(\"#998\") in a string {";
    (void) brace;
    LPLPLUGIN_NOT_IMPLEMENTED("LplKernel#350 second, " "concatenated");
}

void Partial::unwritten()
{
    // TODO(#141): read the replay file.
    LPL_ASSERT(false && "unimplemented");
}

const char *Complete::raw() const { return R"(}{ "} a raw string)"; }

int Complete::big() const { return '{' == '}' ? 0 : 1'000'000; }

namespace detail::inner {

void helper()
{
    LPL_NOT_IMPLEMENTED("a stub that cites no issue");
}

} // namespace detail::inner

Stubbed::Stubbed() : _count{0}
{
    LPL_NOT_IMPLEMENTED("#317 count the actuators");
}

} // namespace lpl::haptic
EOF

cat > "$repo/kernel/park.c" <<'EOF'
#include <kernel/config.h>

static int helper(int value)
{
    return value + 1;
}

/* A block comment with a fake brace } and a fake KERNEL_NOT_IMPLEMENTED("#997") */
void kernel_park(void)
{
    const char *fake = "{";
    (void) fake;
    KERNEL_NOT_IMPLEMENTED("LplKernel#350 park the processor");
}

#if 0
void dead(void)
{
    KERNEL_NOT_IMPLEMENTED("#996 dead code is not counted");
}
#endif

int kernel_ready(void)
{
    LPL_TODO("#77 say when it is ready");
    return helper(0);
}
EOF

cat > "$repo/kernel/timer.c" <<'EOF'
#define KERNEL_TIMER_STUB(what) KERNEL_NOT_IMPLEMENTED(what)

int kernel_timer_arm(int ticks)
{
    (void) ticks;
    KERNEL_NOT_IMPLEMENTED("#351 arm the timer");
}
EOF

cat > "$repo/kernel/broken.c" <<'EOF'
#ifdef KERNEL_WIDE
void kernel_broken(int wide) {
#else
void kernel_broken(void) {
#endif
    KERNEL_NOT_IMPLEMENTED("#5 a head that differs between two branches");
}
EOF

cat > "$repo/pack/include/lpl/pack/Section.hpp" <<'EOF'
#pragma once

namespace lpl::pack {

// TODO(#220): declarations only, no implementation yet.

} // namespace lpl::pack
EOF

printf 'void hidden(void) { KERNEL_NOT_IMPLEMENTED("#995 in a hidden directory"); }\n' > "$repo/.hidden/hidden.c"
printf 'LPL_NOT_IMPLEMENTED("#994 not a C or C++ file")\n' > "$repo/kernel/notes.txt"

json="$work/census.json"
python3 -I "$census" "$repo" --json "$json" --markdown "$work/census.md" > "$work/out" 2>&1
record $? "the census of the fixtures exits with 0 without --strict"
python3 -I -c 'import json, sys; json.load(open(sys.argv[1]))' "$json" > /dev/null 2>&1
record $? "the JSON parses"
expect_value "the JSON has the documented keys, in order" \
    "['repo', 'commit', 'generated', 'totals', 'stubs', 'untracked', 'scopes']" "list(d)"
expect_value "the totals have the documented keys" \
    "['tracked', 'untracked', 'without_issue', 'scopes'] ['existe', 'partiel', 'cible']" \
    "list(d['totals']), list(d['totals']['scopes'])"
expect_value "a stub, an untracked form and a scope have the documented keys" \
    "['file', 'line', 'macro', 'scope', 'what', 'issues'] ['file', 'line', 'form', 'scope', 'issues'] ['kind', 'functions', 'stubbed', 'status']" \
    "list(d['stubs'][0]), list(d['untracked'][0]), list(next(iter(d['scopes'].values())))"
expect_value "the repository is named after its directory, with no commit outside git" "Fixture None" "d['repo'], d['commit']"
expect_value "the generation date is ISO 8601" "True" \
    "__import__('re').fullmatch(r'\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\dZ', d['generated']) is not None"

expect_value "nine tracked stubs, three untracked forms, one tracked without an issue" "9 3 1" \
    "d['totals']['tracked'], d['totals']['untracked'], d['totals']['without_issue']"
expect_value "fake stubs in comments, literals, #if 0, hidden directories and other files are not counted" "[]" \
    "[s for s in d['stubs'] + d['untracked'] if set(s['issues']) & {'#999', '#998', '#997', '#996', '#995', '#994'}]"

expect_value "a class whose every function is a stub is cible, its constructor included" "cible 4 4" \
    "d['scopes']['lpl::haptic::Stubbed']['status'], d['scopes']['lpl::haptic::Stubbed']['functions'], d['scopes']['lpl::haptic::Stubbed']['stubbed']"
expect_value "a class with written and unwritten functions is partiel, its untracked assertion included" "partiel 2 1" \
    "d['scopes']['lpl::haptic::Partial']['status'], d['scopes']['lpl::haptic::Partial']['functions'], d['scopes']['lpl::haptic::Partial']['stubbed']"
expect_value "a complete class is not listed without --all" "False" "'lpl::haptic::Complete' in d['scopes']"
expect_value "a nested namespace whose only function is a stub is cible, and so is its parent" "cible namespace cible" \
    "d['scopes']['lpl::haptic::detail::inner']['status'], d['scopes']['lpl::haptic::detail']['kind'], d['scopes']['lpl::haptic::detail']['status']"
expect_value "a namespace counts its classes and nested namespaces" "partiel 11 6" \
    "d['scopes']['lpl::haptic']['status'], d['scopes']['lpl::haptic']['functions'], d['scopes']['lpl::haptic']['stubbed']"
expect_value "a C file with a stubbed and a written function is partiel" "file partiel 3 2" \
    "d['scopes']['kernel/park.c']['kind'], d['scopes']['kernel/park.c']['status'], d['scopes']['kernel/park.c']['functions'], d['scopes']['kernel/park.c']['stubbed']"
expect_value "a C file whose only function is a stub is cible" "cible 1 1" \
    "d['scopes']['kernel/timer.c']['status'], d['scopes']['kernel/timer.c']['functions'], d['scopes']['kernel/timer.c']['stubbed']"
expect_value "a namespace of declarations only, with a TODO, is cible" "cible 0" \
    "d['scopes']['lpl::pack']['status'], d['scopes']['lpl::pack']['functions']"

stub_scopes="sorted((s['scope'], s['macro']) for s in d['stubs'])"
expect_value "each tracked stub takes the qualified name of its function, a free C function its name alone" \
    "[('kernel/broken.c', 'KERNEL_NOT_IMPLEMENTED'), ('kernel_park', 'KERNEL_NOT_IMPLEMENTED'), ('kernel_timer_arm', 'KERNEL_NOT_IMPLEMENTED'), ('lpl::haptic::Stubbed::Stubbed', 'LPL_NOT_IMPLEMENTED'), ('lpl::haptic::Stubbed::first', 'LPL_NOT_IMPLEMENTED'), ('lpl::haptic::Stubbed::second', 'LPLPLUGIN_NOT_IMPLEMENTED'), ('lpl::haptic::Stubbed::second', 'LPLPLUGIN_STUB'), ('lpl::haptic::Stubbed::third', 'LPLPLUGIN_STUB'), ('lpl::haptic::detail::inner::helper', 'LPL_NOT_IMPLEMENTED')]" \
    "$stub_scopes"
expect_value "a file whose braces do not balance keeps its stub, attached to the file" "kernel/broken.c" \
    "[s['scope'] for s in d['stubs'] if s['file'] == 'kernel/broken.c'][0]"
grep -q 'kernel/broken.c: its braces do not balance' "$work/census.md"; record $? "and the summary says why"
expect_value "an untracked form keeps its exact text and its scope" \
    "[('LPL_ASSERT(false && \"unimplemented\")', 'lpl::haptic::Partial::unwritten'), ('LPL_TODO(\"#77 say when it is ready\")', 'kernel_ready'), ('TODO(#220)', 'lpl::pack')]" \
    "sorted((s['form'], s['scope']) for s in d['untracked'])"
expect_value "the stubs' lines are where their markers stand" "[('haptic/src/Pulse.cpp', 8), ('kernel/park.c', 13)]" \
    "[(s['file'], s['line']) for s in d['stubs'] if s['what'].startswith('#317 map') or s['scope'] == 'kernel_park']"

expect_value "an issue is read at the start of the text" "['#317']" \
    "[s['issues'] for s in d['stubs'] if s['scope'] == 'lpl::haptic::Stubbed::first'][0]"
expect_value "another repository's issue is read, from concatenated literals" "LplKernel#350 second, concatenated ['LplKernel#350']" \
    "' '.join(str(v) for s in d['stubs'] if s['macro'] == 'LPLPLUGIN_NOT_IMPLEMENTED' for v in (s['what'], s['issues']))"
expect_value "a _STUB macro's text and issue are read" "['#320']" \
    "[s['issues'] for s in d['stubs'] if s['scope'] == 'lpl::haptic::Stubbed::third'][0]"
expect_value "a TODO(#N) comment is folded into the assertion of its function, with its issue" "['#141']" \
    "[s['issues'] for s in d['untracked'] if s['scope'] == 'lpl::haptic::Partial::unwritten'][0]"
expect_value "a stub without an issue has none" "[]" \
    "[s['issues'] for s in d['stubs'] if s['scope'].endswith('helper')][0]"

grep -q '^### haptic$' "$work/census.md" && grep -q '^### kernel$' "$work/census.md" && grep -q '^### pack$' "$work/census.md"
record $? "the summary has one table per module"
sed -n '/^## Tracked stubs without an issue/,/^## /p' "$work/census.md" | grep -q 'lpl::haptic::detail::inner::helper'
record $? "the summary lists the stub without an issue"
sed -n '/^## Forms to migrate/,/^## /p' "$work/census.md" | grep -qF 'haptic/src/Pulse.cpp:21 `LPL_ASSERT(false && "unimplemented")`'
record $? "the summary lists the forms to migrate"
python3 -I "$census" "$repo" > "$work/stdout" 2>&1
cmp -s <(sed 1,3d "$work/stdout") <(sed 1,3d "$work/census.md")
record $? "without --json or --markdown, the summary goes to stdout"

python3 -I "$census" "$repo" --all --json "$work/all.json" > /dev/null 2>&1
json="$work/all.json"
expect_value "--all lists a complete class as existe, every function counted" "existe 4 0" \
    "d['scopes']['lpl::haptic::Complete']['status'], d['scopes']['lpl::haptic::Complete']['functions'], d['scopes']['lpl::haptic::Complete']['stubbed']"
expect_value "the totals count every scope, with --all or without" "True" \
    "d['totals']['scopes'] == __import__('json').load(open('$work/census.json'))['totals']['scopes'] and sum(d['totals']['scopes'].values()) == len(d['scopes'])"

python3 -I "$census" "$repo" --strict --json "$work/strict.json" > /dev/null 2> "$work/strict.err"
[ $? -eq 1 ] && grep -q 'haptic/src/Pulse.cpp:32: LPL_NOT_IMPLEMENTED cites no issue' "$work/strict.err"
record $? "--strict exits with 1 and names the tracked stub that cites no issue"
[ -f "$work/strict.json" ]; record $? "--strict still writes the census"
sed -i 's/"a stub that cites no issue"/"#352 a stub that cites its issue"/' "$repo/haptic/src/Pulse.cpp"
python3 -I "$census" "$repo" --strict > /dev/null 2>&1
record $? "--strict exits with 0 once every tracked stub cites an issue"

python3 -I "$census" "$repo" --exclude kernel --json "$work/excluded.json" > /dev/null 2>&1
json="$work/excluded.json"
expect_value "--exclude leaves out a directory" "[]" "[s for s in d['stubs'] if s['file'].startswith('kernel/')]"
python3 -I "$census" "$repo" --include 'kernel/*.c' --exclude 'kernel/broken.c' --json "$work/included.json" > /dev/null 2>&1
json="$work/included.json"
expect_value "--include keeps only what it matches, less what --exclude matches" "['kernel/park.c', 'kernel/timer.c']" \
    "sorted({s['file'] for s in d['stubs'] + d['untracked']})"

git -C "$repo" init --quiet && git -C "$repo" -c user.name=test -c user.email=test@example.invalid commit --quiet --allow-empty -m first
python3 -I "$census" "$repo" --json "$work/git.json" > /dev/null 2>&1
json="$work/git.json"
expect_value "in a git repository, the commit is its short hash" "$(git -C "$repo" rev-parse --short HEAD)" "d['commit']"

python3 -I "$census" "$repo" --unknown > /dev/null 2>&1
[ $? -eq 2 ]; record $? "an unknown option exits with 2"
python3 -I "$census" "$work/none" > /dev/null 2> "$work/out"
[ $? -eq 2 ] && grep -q 'none: not a directory' "$work/out"
record $? "a root that is not a directory exits with 2 and is named"

if [ "$failures" -eq 0 ]; then
    echo "ALL PASS (0 failures, $checks checks)"
else
    echo "$failures failure(s) out of $checks checks"
    exit 1
fi
