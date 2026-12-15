#!/usr/bin/env python3

import json
import sys

from pin_manager import PinManager


def main():
    try:
        request = json.load(sys.stdin)

        if not isinstance(request, dict):
            raise ValueError("Invalid request")

        pin = request.get("pin")

        if not isinstance(pin, str):
            raise ValueError("Invalid PIN")

        manager = PinManager()

        if not manager.is_configured():
            print(json.dumps({
                "configured": False,
                "verified": False
            }))
            return 2

        verified = manager.verify_pin(pin)

        print(json.dumps({
            "configured": True,
            "verified": verified
        }))

        return 0

    except Exception as error:
        print(json.dumps({
            "configured": True,
            "verified": False,
            "error": str(error)
        }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
