import sys

from . import __version__
from .ui.app import main

if "--version" in sys.argv[1:]:
    print(f"Browmove {__version__}")
else:
    sys.exit(main())
