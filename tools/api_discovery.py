#!/usr/bin/env python3
"""API Discovery Helper - Test and analyze JSON endpoints."""

import json
import sys
from typing import Optional, Dict, Any

import requests
from pprint import pprint


def test_endpoint(url: str, params: Optional[Dict[str, str]] = None) -> None:
    """
    Test an API endpoint and display results.

    Args:
        url: API endpoint URL
        params: Query parameters (optional)
    """
    print("=" * 80)
    print("API ENDPOINT TESTER")
    print("=" * 80)
    print(f"\nURL: {url}")
    if params:
        print(f"Parameters: {params}")
    print()

    try:
        # Make request
        print("Making request...")
        response = requests.get(url, params=params, timeout=10)

        print(f"Status Code: {response.status_code}")
        print(f"Content-Type: {response.headers.get('content-type', 'unknown')}")
        print()

        # Try to parse as JSON
        try:
            data = response.json()
            print("✓ Response is valid JSON")
            print()
            print("Response Structure:")
            print("-" * 80)
            pprint(data, depth=3, width=120)
            print()

            # Analyze structure
            analyze_structure(data)

        except json.JSONDecodeError:
            print("✗ Response is NOT JSON")
            print()
            print("First 500 characters of response:")
            print(response.text[:500])

    except requests.RequestException as e:
        print(f"✗ Request failed: {e}")


def analyze_structure(data: Any, prefix: str = "") -> None:
    """
    Analyze JSON structure to find price/product data.

    Args:
        data: JSON data
        prefix: Current path in structure
    """
    findings = []

    def search(obj, path=""):
        """Recursively search for interesting fields."""
        if isinstance(obj, dict):
            for key, value in obj.items():
                new_path = f"{path}.{key}" if path else key

                # Check for interesting fields
                key_lower = key.lower()
                if any(keyword in key_lower for keyword in [
                    'price', 'cost', 'amount', 'sale',
                    'product', 'item', 'sku', 'id',
                    'stock', 'available', 'inventory',
                    'name', 'title', 'description',
                    'url', 'link', 'href'
                ]):
                    findings.append((new_path, type(value).__name__, str(value)[:100]))

                # Recurse
                if isinstance(value, (dict, list)) and len(str(value)) < 10000:
                    search(value, new_path)

        elif isinstance(obj, list) and obj:
            # Check first item
            search(obj[0], f"{path}[0]")

    search(data)

    if findings:
        print("\n" + "=" * 80)
        print("INTERESTING FIELDS FOUND:")
        print("=" * 80)
        print(f"{'Path':<40} {'Type':<15} {'Sample Value'}")
        print("-" * 80)
        for path, type_name, value in findings[:30]:  # Show first 30
            print(f"{path:<40} {type_name:<15} {value}")


def interactive_mode():
    """Run interactive API testing."""
    print("\n" + "=" * 80)
    print("API DISCOVERY - INTERACTIVE MODE")
    print("=" * 80)
    print()
    print("Instructions:")
    print("1. Open Carhartt.com in Chrome")
    print("2. Open DevTools (F12) → Network tab → Filter by 'Fetch/XHR'")
    print("3. Search for K87")
    print("4. Find requests with 'api', 'search', 'product' in URL")
    print("5. Right-click request → Copy → Copy URL")
    print("6. Paste URL here to test")
    print()
    print("Commands:")
    print("  test <url>          - Test an API endpoint")
    print("  help                - Show this help")
    print("  quit                - Exit")
    print()

    while True:
        try:
            cmd = input("api> ").strip()

            if not cmd:
                continue

            if cmd == "quit":
                break

            if cmd == "help":
                print("\nPaste a URL from Chrome DevTools Network tab")
                print("Example: test https://api.carhartt.com/search?q=K87")
                continue

            if cmd.startswith("test "):
                url = cmd[5:].strip()
                test_endpoint(url)
                print()

            elif cmd.startswith("http"):
                # Auto-detect URL
                test_endpoint(cmd)
                print()

            else:
                print("Unknown command. Type 'help' or 'quit'")

        except KeyboardInterrupt:
            print("\nExiting...")
            break
        except Exception as e:
            print(f"Error: {e}")


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Test API endpoints")
    parser.add_argument("url", nargs="?", help="API endpoint URL to test")
    parser.add_argument("--param", action="append", help="Query parameter (key=value)")
    args = parser.parse_args()

    if args.url:
        # Parse params
        params = {}
        if args.param:
            for p in args.param:
                if "=" in p:
                    key, value = p.split("=", 1)
                    params[key] = value

        test_endpoint(args.url, params if params else None)
    else:
        # Interactive mode
        interactive_mode()


if __name__ == "__main__":
    main()
