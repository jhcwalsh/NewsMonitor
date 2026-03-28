from __future__ import annotations

import argparse
from pathlib import Path

from .pipeline import run_all_pipelines


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a daily topic-focused news digest.")
    parser.add_argument("command", choices=["run", "ytd"], help="Command to execute.")
    parser.add_argument(
        "--config",
        default=str(Path("config") / "monitor.toml"),
        help="Path to TOML configuration file.",
    )
    parser.add_argument(
        "--include-seen",
        action="store_true",
        help="Include articles already recorded in the seen-items database.",
    )
    parser.add_argument(
        "--topic",
        help="Optional topic id to generate a single digest instead of all configured topics.",
    )
    args = parser.parse_args()
    if args.command == "run":
        output_paths = run_all_pipelines(args.config, include_seen=args.include_seen, topic_id=args.topic)
        for output_path in output_paths:
            print(f"Digest written to {output_path}")
    if args.command == "ytd":
        output_paths = run_all_pipelines(args.config, topic_id=args.topic, ytd=True)
        for output_path in output_paths:
            print(f"Digest written to {output_path}")


if __name__ == "__main__":
    main()
