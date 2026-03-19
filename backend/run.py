#!/usr/bin/env python3
"""PyInstaller entry point for workbench-backend.

This wrapper ensures proper module resolution when running as a frozen binary.
"""
import sys
import os

def main():
    try:
        from app.main import main as run_server
        run_server()
    except Exception as e:
        import traceback
        print(f"[FATAL] Backend failed to start: {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
