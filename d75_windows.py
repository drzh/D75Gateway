"""Entry point for the console Windows executable."""
import sys
from d75gateway.windows_app import main

if __name__ == '__main__':
    if len(sys.argv) == 1:
        sys.argv.append('--console')
    main()
