"""Reconstruct the user content used for each DSH input trial."""

import sys
from pathlib import Path

from paired import GUIDE, LEGACY

HINTS = """Formatting rules for Flow 2
- First line exactly flow 2 followed by the bare case ID. No problem_type or extra keys. Physics determines the problem type.
- Use spaces only between arguments. No commas, equals signs only for param. Write all parameters on one line, e.g. param a=3[mm] b=2[K]. Use parameter names when given. For literal properties use bare SI numbers or a number immediately followed by [unit].
- Example geometry syntax: rect panel region a a 0 0. The domain is region. For solid or fluid use a material ID then the domain name then properties. solid assigns a material, block creates geometry.
- Boundary commands have FOUR arguments after the command. Examples of syntax only:
inlet feed_bc feed region.left speed
outlet exit_bc exit region.right 0
temp bath_bc bath region.bottom bath_temperature
flux source_bc source region.top load 7
In the last line 7 is the required fifth argument for expected watts on a 3D face. Use the requested boundary IDs and selection names, not these illustrative values. Reuse the same selection name for two physical conditions on the same face.
- For a solid alone use heat. For conjugate flow use laminar on the fluid, heat and couple two_way on separate lines. The default coupling ID is nitf. No study or mesh keywords beyond the guide."""
PILOT = ("DOMAIN is a named selection, not a numeric ID or feature. "
         "A boundary command needs both a selection name and DOMAIN.SIDE.")
INSTRUCTIONS = {
    "json": "Return only the complete case JSON object as plain text, no markdown.",
    "flow": "Return only the complete Flow 2 program as plain text, no markdown.",
    "mcp": ('The full command guide follows. Do not inspect. Call mcp__scut__eval directly with the complete '
            'Flow 2 code, revision=0, out="input". Correct any errors, at most 3 eval calls. '
            'On input_ready stop and reply with only the input_id. Do not print the program.'),
}


def prompt(task, arm, guide="guided"):
    cases = Path(__file__).with_name("tasks.md").read_text(encoding="utf8")
    brief = cases.split("## " + task + "\n")[1].split("## ")[0].strip()
    syntax = LEGACY if arm == "json" else GUIDE + "\n" + (PILOT if guide == "pilot" else HINTS)
    return ("Deliver one build_only input. No native execution, no solve. " + INSTRUCTIONS[arm]
            + "\n" + syntax + "\n\nTask\n" + brief)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    sys.stdout.write(prompt(*sys.argv[1:]))
