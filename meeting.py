#!/usr/bin/env python3
"""One meeting, every time zone. Run: python3 meeting.py --help"""

import sys

from meeting_time.cli import main

if __name__ == "__main__":
    sys.exit(main())
