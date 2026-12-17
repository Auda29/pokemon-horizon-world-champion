"""M5 donor boundary. Only reviewed identities and hashes leave private staging."""

from collections import defaultdict
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

from .kanto_living_m5 import Dialogue

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "johto": ("pokeheartgold", "708163e10169173d2bbab252538231721d983155"),
    "sinnoh": ("pokeplatinum", "1dc13dcea40c04ab53f1f607de46023dc409ef20"),
    "kanto": ("pokefirered", "ce6406d8c2eaf46d543c8a2606de0c3cb1951982"),
    "johto_gba": ("pokehns-expansion", "167aa6d537b109bb229c231ddce4616974c4da71"),
    "sinnoh_gba": ("sinnoh-pokeemerald-expansion", "762efac5eda195c59af3962cb39043c899720dc3"),
}


@contextmanager
def archive(region, paths, root=ROOT):
    name, commit = PINS[region]
    lock = json.loads((root / "config/gba-engine.lock.json").read_text())
    if lock["donors"][region]["commit"] != commit:
        raise ValueError(f"{region}: donor pin changed")
    repo = root / ".local" / name
    if not repo.is_dir():
        common = subprocess.check_output(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                         cwd=root, text=True).strip()
        repo = Path(common).parent / ".local" / name
    with tempfile.TemporaryDirectory(prefix="m5-parity-") as work, tempfile.TemporaryFile() as output:
        subprocess.run(["git", "--no-optional-locks", "archive", commit, "--", *paths],
                       cwd=repo, stdout=output, check=True)
        output.seek(0)
        with tarfile.open(fileobj=output) as stream:
            stream.extractall(work, filter="data")
        yield Path(work), commit


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Labels:
    def __init__(self, sources):
        self.labels = defaultdict(list)
        for source in sources:
            for label, body in re.findall(r"^(\w+)::?[^\n]*\n(.*?)(?=^\w+::?|\Z)", source, re.M | re.S):
                self.labels[label].append([line.strip() for line in body.splitlines()
                                           if line.strip() and not line.lstrip().startswith("@")])

    def resolve(self, label):
        if len(self.labels[label]) != 1:
            raise ValueError(f"Missing or ambiguous donor label {label}")
        return self.labels[label][0]

    def text(self, label, substitutions=None):
        parts = []
        for line in self.resolve(label):
            match = re.fullmatch(r'\.string\s+"([^"]*)"(?:\s*@.*)?', line)
            if not match:
                raise ValueError(f"{label}: expected literal")
            parts.append(match[1])
            if match[1].endswith("$"):
                value = "".join(parts)[:-1]
                for key, replacement in (substitutions or {}).items():
                    value = value.replace(key, replacement)
                if "$" in value or re.search(r"[{}]|\\(?![nlp])", value.replace("{PLAYER}", "")):
                    raise ValueError(f"{label}: unsupported substitution or control")
                return value
        raise ValueError(f"{label}: unterminated donor string")

    def civilian(self, label, active=()):
        """Validate *all* arms before choosing policy. Never emit donor bytecode."""
        if label in active:
            raise ValueError(f"{label}: script cycle")
        ops = self.resolve(label)
        if not ops or ops[-1] != "end":
            raise ValueError(f"{label}: missing end")
        result = []
        for op in ops[:-1]:
            if op in ("lock", "faceplayer", "release", "closemessage"):
                continue
            message = re.fullmatch(r"msgbox (\w+)(?:, MSGBOX_(NPC|DEFAULT|YESNO|AUTOCLOSE))?", op)
            branch = re.fullmatch(r"goto_if_(?:eq|ge|set|unset) (\w+), (?:\w+, )?(\w+)", op)
            if message:
                result.append((message[2], message[1]))
            elif branch:
                result.extend(self.civilian(branch[2], (*active, label)))
            else:
                raise ValueError(f"{label}: unsafe civilian instruction {op.split()[0]}")
        if not result:
            raise ValueError(f"{label}: no literal")
        return result

    def battle(self, label, ignored_callbacks=()):
        first, *rest = self.resolve(label)
        command, args = first.split(" ", 1)
        fields = args.split(", ")
        double = command == "trainerbattle_double"
        if fields[-1] in ignored_callbacks:
            fields.pop()
        if command not in ("trainerbattle_single", "trainerbattle_double") or len(fields) != 3 + double:
            raise ValueError(f"{label}: unsupported battle")
        # Strip FireRed's Vs. Seeker and Fame Checker callbacks, never copy them.
        post, = [line.split()[1].rstrip(",") for line in rest if line.startswith("msgbox ")]
        return fields[0], [*fields[1:3], post, *fields[3:]]


class DonorDialogue(Dialogue):
    def width(self, line):
        # Seven input glyphs. Bound even names from other language saves.
        return (super().width(line.replace("{PLAYER}", ""))
                + line.count("{PLAYER}") * 7 * max(self.widths[:256]))

    def render(self, label, value):
        paragraphs = []
        for part in value.split(r"\p"):
            rows = []
            line = ""
            for word in re.sub(r"\\[ln]", " ", part).split():
                candidate = (line + " " + word).strip()
                if self.width(candidate) > 208:
                    rows.append(line)
                    candidate = word
                line = candidate
            rows.append(line)
            if any(not row or self.width(row) > 208 for row in rows):
                raise ValueError(f"{label}: line cannot fit")
            self.max_width = max(self.max_width, *(self.width(row) for row in rows))
            paragraphs.append(rows[0] + (r"\n" + r"\l".join(rows[1:]) if len(rows) > 1 else ""))
        rendered = r"\p".join(paragraphs)
        self.scripts.append(f'{label}::\n\t.string "{rendered}$"')
        encoded = bytearray()
        for token in re.findall(r"\{PLAYER\}|\\[nlp]|.", rendered):
            if token == "{PLAYER}":
                encoded.extend((0xFD, 1))
            elif token.startswith("\\"):
                encoded.append({r"\n": 0xFE, r"\p": 0xFB, r"\l": 0xFA}[token])
            else:
                encoded.append(self.glyph[token])
        return digest(encoded)
