"""Check what real pharmacists said against Vaido's understanding (field research, 12 Dec 2026).

    python -m backend.field_check docs/field/utterances.txt
    python -m backend.field_check -          # paste lines, then Ctrl-D

One utterance per line, exactly as the pharmacist said it (English letters or Telugu/Hindi/Kannada script).
Lines starting with # are notes and are skipped. Optional expected answer after ' => ', for example:
    Glycomet 500 one-zero-one after food => Glycomet 500 mg 1-0-1 after

For each medicine line it prints what Vaido filled and which of the five fields it got:
name, strength, when to take, food, days or long-term. The total at the end is the number for the pitch
("Vaido understood 41 of 48 fields pharmacists actually said"). Rules only; nothing is sent anywhere.
"""
import argparse
import sys

from . import vaido_voice

FIELDS = ("name", "strength", "when", "food", "days")


def fields_of(r: dict) -> dict:
    return {
        "name": r.get("name") or "",
        "strength": r.get("strength") or "",
        "when": f'{r["morning"]}-{r["afternoon"]}-{r["night"]}' if (r["morning"] or r["afternoon"] or r["night"]) else "",
        "food": r.get("food_timing") or "",
        "days": f'{r["duration_days"]} days' if r.get("duration_days") else ("long-term" if r.get("is_chronic") else ""),
    }


def check(line: str) -> dict:
    said, _, want = line.partition(" => ")
    out = vaido_voice.understand(said.strip())
    rows = [fields_of(r) for r in out.get("rows", [])]
    got = sum(1 for r in rows for f in FIELDS if r[f])
    return {"said": said.strip(), "want": want.strip(), "kind": out["kind"], "rows": rows, "got": got,
            "of": len(rows) * len(FIELDS), "patient": out.get("patient"), "family": out.get("family"),
            "command": out.get("command"), "doctor": out.get("doctor")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="text file, one utterance per line ('-' for stdin)")
    args = ap.parse_args()
    src = sys.stdin if args.file == "-" else open(args.file, encoding="utf-8")
    lines = [ln.strip() for ln in src if ln.strip() and not ln.strip().startswith("#")]
    total_got = total_of = missed = 0
    for i, line in enumerate(lines, 1):
        c = check(line)
        print(f"\n{i}. {c['said']}")
        if c["want"]:
            print(f"   expected: {c['want']}")
        if c["kind"] == "unknown":
            missed += 1
            print("   !! Vaido understood nothing here")
        for r in c["rows"]:
            gaps = [f for f in FIELDS if not r[f]]
            shown = " | ".join(r[f] for f in FIELDS if r[f])
            print(f"   medicine: {shown}" + (f"   (missing: {', '.join(gaps)})" if gaps else "   (all 5)"))
        if c["patient"]:
            print(f"   patient: {c['patient']}")
        if c["family"]:
            print(f"   family: {c['family']}")
        if c["command"]:
            print(f"   command: {c['command']}")
        if c["doctor"]:
            print(f"   doctor: {c['doctor']}")
        total_got += c["got"]
        total_of += c["of"]
    print("\n" + "-" * 60)
    print(f"{len(lines)} lines. Medicine fields understood: {total_got} of {total_of}"
          + (f" ({round(100 * total_got / total_of)}%)" if total_of else "")
          + (f". Not understood at all: {missed} line(s)." if missed else "."))
    print("A missing field is not always Vaido's fault: the pharmacist may not have said it. Check each one.")


if __name__ == "__main__":
    main()
