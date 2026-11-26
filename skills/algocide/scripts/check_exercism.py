"""Check the Exercism slots in an /algocide study guide.

Usage: python3 check_exercism.py <guide.md> <config_dir>

<config_dir> holds one <track>.json per track: the track's config.json from
https://raw.githubusercontent.com/exercism/<track>/main/config.json

Exit 0 and print "OK <n> links" when every card has exactly one
**Exercism:** slot and every linked slug exists and is active.
Otherwise exit 1 and print one "card <n>: <problem>" line per problem.
"""

import json
import re
import sys
from pathlib import Path


class ExercismCheck:
    CARD = re.compile(r"^## (\d+)\. ")
    SLOT = "**Exercism:**"
    LINK = re.compile(r"https://exercism\.org/tracks/([a-z0-9-]+)/exercises/([a-z0-9-]+)")
    ANY_URL = re.compile(r"(?:https?://)?(?:www\.)?exercism\.org/[^\s)\]>`]*", re.IGNORECASE)
    NOT_AVAILABLE = re.compile(r"track not available \(([^)]+)\)")
    FENCE = re.compile(r"^\s*```([A-Za-z0-9+#-]+)", re.MULTILINE)
    CLI_LINE = re.compile(
        r"^Exercism CLI: (installed \([^)]+\), configured\."
        r"|installed \([^)]+\), not configured — .+"
        r"|not installed — .+)$",
        re.MULTILINE,
    )
    EMPTY_FORMS = ("none fits.", "track not available (")
    INACTIVE = {"deprecated", "wip"}
    MAX_LINKS = 2
    # Code-fence language tag -> Exercism track slug. Unknown tags skip the
    # language check.
    FENCE_TRACK = {
        "rust": "rust", "rs": "rust", "python": "python", "py": "python",
        "go": "go", "javascript": "javascript", "js": "javascript",
        "typescript": "typescript", "ts": "typescript", "java": "java",
        "c": "c", "cpp": "cpp", "c++": "cpp", "csharp": "csharp", "cs": "csharp",
        "c#": "csharp", "fsharp": "fsharp", "f#": "fsharp", "ruby": "ruby",
        "rb": "ruby", "kotlin": "kotlin", "kt": "kotlin", "swift": "swift",
        "elixir": "elixir", "ex": "elixir", "haskell": "haskell", "hs": "haskell",
        "bash": "bash", "sh": "bash", "shell": "bash", "perl": "perl5",
        "lisp": "common-lisp", "elisp": "emacs-lisp", "nix": "nix",
    }

    @staticmethod
    def cards(text):
        """Return [(card_number, card_text)] for each '## <n>. ' section."""
        cards, number, lines = [], None, []
        for line in text.splitlines():
            if line.startswith("## "):
                if number is not None:
                    cards.append((number, "\n".join(lines)))
                match = ExercismCheck.CARD.match(line)
                number, lines = (match.group(1), []) if match else (None, [])
            elif number is not None:
                lines.append(line)
        if number is not None:
            cards.append((number, "\n".join(lines)))
        return cards

    @staticmethod
    def track_list(config_dir, track, cache):
        """Return ("ok", {slug: status}), ("missing", None) or ("inactive", None).

        A track is "inactive" when its config.json has "active": false: the
        list exists on GitHub, but the track is not launched on exercism.org.
        """
        if track not in cache:
            path = Path(config_dir) / f"{track}.json"
            if not path.is_file():
                cache[track] = ("missing", None)
            else:
                data = json.loads(path.read_text())
                if data.get("active") is False:
                    cache[track] = ("inactive", None)
                else:
                    practice = data["exercises"]["practice"]
                    cache[track] = ("ok", {
                        e["slug"]: e.get("status", "active") for e in practice
                    })
        return cache[track]

    @staticmethod
    def check_empty_form(number, slot_text, config_dir, cache):
        """Check a slot with no links: 'none fits.' or 'track not available (t).'"""
        text = slot_text.strip()
        if text.startswith("none fits."):
            return []
        match = ExercismCheck.NOT_AVAILABLE.match(text)
        if match:
            track = match.group(1)
            if ExercismCheck.track_list(config_dir, track, cache)[0] == "ok":
                return [f"card {number}: says track '{track}' is not available, but its list was fetched and is active"]
            return []
        return [f"card {number}: Exercism slot has no link and no allowed empty form"]

    @staticmethod
    def card_track(body):
        """Return the track for the card's first code fence, or None if unknown."""
        match = ExercismCheck.FENCE.search(body)
        if not match:
            return None
        return ExercismCheck.FENCE_TRACK.get(match.group(1).lower())

    @staticmethod
    def check_card(number, body, config_dir, cache):
        """Return (problems, link_count) for one card."""
        slots = body.count(ExercismCheck.SLOT)
        if slots != 1:
            return [f"card {number}: expected 1 Exercism slot, found {slots}"], 0
        slot_text = body.split(ExercismCheck.SLOT, 1)[1].split("\n- ", 1)[0]
        problems = []
        if "```" in slot_text:
            problems.append(f"card {number}: Exercism slot is inside a code block, so its links do not render")
        for url in ExercismCheck.ANY_URL.findall(slot_text):
            if not ExercismCheck.LINK.fullmatch(url):
                problems.append(f"card {number}: malformed Exercism link '{url}'")
        links = ExercismCheck.LINK.findall(slot_text)
        if not links:
            if problems:
                return problems, 0
            return ExercismCheck.check_empty_form(number, slot_text, config_dir, cache), 0
        if len(links) > ExercismCheck.MAX_LINKS:
            problems.append(f"card {number}: {len(links)} links, max {ExercismCheck.MAX_LINKS}")
        expected_track = ExercismCheck.card_track(body)
        for track, slug in links:
            if expected_track and track != expected_track:
                problems.append(f"card {number}: links track '{track}' but the excerpt is '{expected_track}'")
            state, slugs = ExercismCheck.track_list(config_dir, track, cache)
            if state == "missing":
                problems.append(f"card {number}: no fetched list for track '{track}'")
            elif state == "inactive":
                problems.append(f"card {number}: track '{track}' is not active on exercism.org")
            elif slug not in slugs:
                problems.append(f"card {number}: '{slug}' is not in the {track} track")
            elif slugs[slug] in ExercismCheck.INACTIVE:
                problems.append(f"card {number}: '{slug}' is {slugs[slug]} in the {track} track")
        return problems, len(links)

    @staticmethod
    def run(guide_path, config_dir):
        cards = ExercismCheck.cards(Path(guide_path).read_text())
        if not cards:
            print("card -: no '## <n>. ' cards found")
            return 1
        cache, problems, total = {}, [], 0
        if not ExercismCheck.CLI_LINE.search(Path(guide_path).read_text()):
            problems.append("header: missing or malformed 'Exercism CLI:' line")
        for number, body in cards:
            card_problems, count = ExercismCheck.check_card(number, body, config_dir, cache)
            problems.extend(card_problems)
            total += count
        if problems:
            print("\n".join(problems))
            return 1
        print(f"OK {total} links")
        return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(ExercismCheck.run(sys.argv[1], sys.argv[2]))
