#!/usr/bin/env python3
"""Generate a Falcon RTR macOS notice payload; never execute it."""

import argparse
import json
import shlex
from typing import Optional

APPLESCRIPT = r'''on run argv
    set noticeMode to item 1 of argv
    set waitSeconds to (item 2 of argv) as integer
    set noticeTitle to item 3 of argv
    set noticeIntro to item 4 of argv
    try
        if noticeMode is "test" then
            set noticeMessage to "TEST ONLY: No reboot is scheduled. This checks whether a Falcon RTR notice can reach your desktop. Select I saw the notice to acknowledge, or Dismiss to stop the test."
            if noticeIntro is not "" then set noticeMessage to noticeIntro & return & return & noticeMessage
            set resultRecord to display dialog noticeMessage buttons {"Dismiss", "I saw the notice"} default button "Dismiss" with title noticeTitle giving up after waitSeconds
            if (gave up of resultRecord) then return "TIMED_OUT"
            if (button returned of resultRecord) is "I saw the notice" then return "NOTICE_ACKNOWLEDGED"
            return "CANCELLED"
        else if noticeMode is "reboot" then
            set noticeMessage to "This Mac will restart immediately through Falcon after you select Ready to reboot. Save all open work first. Select Cancel to stop. If this prompt expires, the reboot will not proceed."
            if noticeIntro is not "" then set noticeMessage to noticeIntro & return & return & noticeMessage
            set resultRecord to display dialog noticeMessage buttons {"Cancel", "Ready to reboot"} default button "Cancel" cancel button "Cancel" with title noticeTitle giving up after waitSeconds
            if (gave up of resultRecord) then return "TIMED_OUT"
            if (button returned of resultRecord) is "Ready to reboot" then return "READY_TO_REBOOT"
            return "CANCELLED"
        else
            error "Unsupported notice mode"
        end if
    on error number -128
        return "CANCELLED"
    end try
end run'''


def quote_argument(value: str) -> str:
    # Keep custom text from terminating RTR's triple-backtick raw payload.
    return "\\`\\`\\`".join(shlex.quote(part) for part in value.split("```"))


def build_payload(
    mode: str,
    timeout_seconds: int,
    title: Optional[str] = None,
    intro: str = "",
) -> dict:
    if mode not in ("test", "reboot"):
        raise ValueError("mode must be test or reboot")
    if not 30 <= timeout_seconds <= 540:
        raise ValueError("timeout must be 30 through 540 seconds")
    if title is None:
        title = "Falcon notice test" if mode == "test" else "Falcon restart notice"

    shell = "\n".join(
        [
            "set -eu",
            "console_user=$(/usr/bin/stat -f '%Su' /dev/console)",
            'case "$console_user" in',
            '  ""|root|loginwindow|_mbsetupuser)',
            "    printf '%s\\n' 'NO_INTERACTIVE_USER'; exit 0 ;;",
            "esac",
            'console_uid=$(/usr/bin/id -u "$console_user")',
            'case "$console_uid" in',
            '  ""|0|*[!0-9]*)',
            "    printf '%s\\n' 'NO_INTERACTIVE_USER'; exit 0 ;;",
            "esac",
            '/bin/launchctl asuser "$console_uid" '
            '/usr/bin/sudo -n -u "$console_user" /usr/bin/osascript -e '
            + shlex.quote(APPLESCRIPT)
            + " "
            + shlex.quote(mode)
            + " "
            + str(timeout_seconds)
            + " "
            + quote_argument(title)
            + " "
            + quote_argument(intro),
        ]
    )
    delimiter = "`" * 3
    return {
        "notice_mode": mode,
        "expected_stdout": (
            "READY_TO_REBOOT" if mode == "reboot" else "NOTICE_ACKNOWLEDGED"
        ),
        "rtr_command": {
            "base_command": "runscript",
            "command_string": (
                f"runscript -Raw={delimiter}{shell}{delimiter} "
                f"-Timeout={timeout_seconds + 30}"
            ),
            "persist": False,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("test", "reboot"), default="test")
    parser.add_argument("--timeout-seconds", type=int, default=180)
    parser.add_argument("--title", help="Custom dialog title; defaults to the mode's title")
    parser.add_argument("--intro", default="", help="Custom introduction before the fixed mode-specific notice")
    args = parser.parse_args()
    try:
        payload = build_payload(args.mode, args.timeout_seconds, args.title, args.intro)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
