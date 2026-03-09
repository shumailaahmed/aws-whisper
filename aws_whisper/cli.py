from __future__ import annotations

import argparse
import json
import sys
import datetime
import platform
import sys as _sys
import shutil
from typing import Any, Dict

from .config import AppConfig, infer_default_region
from .llm import LLMProvider
from .aws_query import execute
from .utils import mask_secret, format_error


class WhisperParser(argparse.ArgumentParser):
    def print_help(self):
        try:
            cfg = AppConfig.load()
            if cfg.show_motd:
                print(build_motd(cfg))
        except Exception:
            pass
        super().print_help()


def cmd_configure(args: argparse.Namespace) -> int:
    cfg = AppConfig.load()
    if cfg.show_motd and not getattr(args, "no_motd", False):
        print(build_motd(cfg))

    print("Configure AWS (ReadOnlyAccess recommended). Press Enter to skip a field.")
    region = input(f"Default region [{cfg.aws.region or infer_default_region() or 'us-east-1'}]: ").strip() or cfg.aws.region or infer_default_region() or "us-east-1"
    profile = input(f"AWS profile [{cfg.aws.profile or ''}]: ").strip() or cfg.aws.profile
    access_key = input(f"Access key id [{mask_secret(cfg.aws.access_key_id or '')}]: ").strip() or cfg.aws.access_key_id
    secret_key = input(f"Secret access key [{mask_secret(cfg.aws.secret_access_key or '')}]: ").strip() or cfg.aws.secret_access_key

    cfg.aws.region = region
    cfg.aws.profile = profile
    cfg.aws.access_key_id = access_key
    cfg.aws.secret_access_key = secret_key

    print("\nConfigure LLM provider (openai, ollama, or dummy).")
    provider = input(f"Provider [{cfg.llm.provider}]: ").strip() or cfg.llm.provider
    api_key = input(f"API key [{mask_secret(cfg.llm.api_key or '')}]: ").strip() or cfg.llm.api_key
    base_url = input(f"Base URL [{cfg.llm.base_url or ''}]: ").strip() or cfg.llm.base_url
    model = input(f"Model [{cfg.llm.model or ''}]: ").strip() or cfg.llm.model

    cfg.llm.provider = provider
    cfg.llm.api_key = api_key
    cfg.llm.base_url = base_url
    cfg.llm.model = model

    try:
        cfg.save()
        print("Saved configuration to ~/.aws-whisper/config.json")
    except Exception as e:
        print(f"Error saving configuration: {format_error(e)}")
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    try:
        if args.question:
            question = args.question
        else:
            if sys.stdin is not None and not sys.stdin.isatty():
                question = "".join(sys.stdin.readlines()).strip()
            else:
                print("Provide a question via argument or pipe text via stdin.")
                return 2
        if not question:
            print("Question cannot be empty.")
            return 2
        cfg = AppConfig.load()
        if cfg.show_motd and not getattr(args, "no_motd", False):
            print(build_motd(cfg))
        llm = LLMProvider(cfg.llm.provider, cfg.llm.api_key, cfg.llm.base_url, cfg.llm.model)
        query = llm.generate(question)
        result = {"summary": "Dry run: no AWS executed", "details": [], "raw": {}} if args.dry_run else execute(query, cfg.to_dict().get("aws", {}))
        if not isinstance(result, dict):
            result = {"summary": "Error: Unexpected result type", "details": [], "raw": {}}
        if args.json:
            print(json.dumps({"query": query, "result": result}, default=str, indent=2))
            return 0
        print(f"Summary: {result.get('summary')}")
        details = result.get("details") or []
        if isinstance(details, list) and details:
            keys = list(details[0].keys())
            print("\n" + " | ".join(keys))
            print("-" * (len(" | ".join(keys)) + 2))
            for row in details:
                print(" | ".join(str(row.get(k, "")) for k in keys))
        elif isinstance(details, dict):
            print(json.dumps(details, default=str, indent=2))
        return 0
    except Exception as e:
        if args.json:
            print(json.dumps({"error": format_error(e)}, default=str))
            return 1
        print(f"Error: {format_error(e)}")
        return 1


def build_parser() -> argparse.ArgumentParser:
    p = WhisperParser(prog="aws-whisper", description="Natural language AWS inquiry interpreter")
    sub = p.add_subparsers(dest="cmd")

    c1 = sub.add_parser("configure", help="Set up AWS and LLM configuration")
    c1.add_argument("--no-motd", action="store_true", help="Hide MOTD banner for this run")
    c1.set_defaults(func=cmd_configure)

    c2 = sub.add_parser("ask", help="Ask a natural language question about AWS")
    c2.add_argument("question", nargs="?", help="Question text; if omitted, read from stdin")
    c2.add_argument("--json", action="store_true", help="Emit structured JSON output")
    c2.add_argument("--dry-run", action="store_true", help="Parse with LLM but skip AWS calls")
    c2.add_argument("--no-motd", action="store_true", help="Hide MOTD banner for this run")
    c2.set_defaults(func=cmd_ask)

    c3 = sub.add_parser("guide", help="Generate AWS CLI commands from natural language")
    c3.add_argument("question", nargs="?", help="Request for commands; if omitted, read from stdin")
    c3.add_argument("--json", action="store_true", help="Emit JSON list of commands")
    c3.add_argument("--no-motd", action="store_true", help="Hide MOTD banner for this run")
    c3.set_defaults(func=cmd_guide)

    return p


def main(argv: list[str] | None = None) -> int:
    try:
        argv = argv or sys.argv[1:]
        parser = build_parser()
        args = parser.parse_args(argv)
        if not hasattr(args, "func"):
            parser.print_help()
            return 1
        return int(args.func(args))
    except Exception as e:
        print(f"Error: {format_error(e)}")
        return 1


def cmd_guide(args: argparse.Namespace) -> int:
    try:
        if args.question:
            question = args.question
        else:
            if sys.stdin is not None and not sys.stdin.isatty():
                question = "".join(sys.stdin.readlines()).strip()
            else:
                print("Provide a request via argument or pipe text via stdin.")
                return 2
        if not question:
            print("Request cannot be empty.")
            return 2
        cfg = AppConfig.load()
        if cfg.show_motd and not getattr(args, "no_motd", False):
            print(build_motd(cfg))
        llm = LLMProvider(cfg.llm.provider, cfg.llm.api_key, cfg.llm.base_url, cfg.llm.model)
        out = llm.generate_cli_commands(question)
        cmds = out.get("commands") or []
        if args.json:
            print(json.dumps({"commands": cmds}, default=str, indent=2))
            return 0
        if not cmds:
            print("No commands available.")
            return 1
        print("Commands:")
        for c in cmds:
            line = c.get("cmd", "")
            desc = c.get("description", "")
            print(f"- {line}" + (f"  # {desc}" if desc else ""))
        return 0
    except Exception as e:
        if args.json:
            print(json.dumps({"error": format_error(e)}, default=str))
            return 1
        print(f"Error: {format_error(e)}")
        return 1


def build_motd(cfg: AppConfig) -> str:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    osname = platform.system()
    region = cfg.aws.region or "default"
    profile = cfg.aws.profile or "default"
    provider = cfg.llm.provider or "dummy"
    width = shutil.get_terminal_size((80, 20)).columns
    def _supports_color():
        if not _sys.stdout.isatty():
            return False
        if platform.system() == "Windows":
            try:
                import colorama
                colorama.just_fix_windows_console()
                return True
            except Exception:
                return False
        if "NO_COLOR" in os.environ:
            return False
        return True
    def _c(s, code):
        return (f"\033[{code}m{s}\033[0m" if _supports_color() else s)
    title = "aws-whisper"
    cloud_top = "      .--.      .--.      .--."
    cloud_mid = "   .-(    ). .-(    ). .-(    )."
    cloud_bot = "  (___.__)__) (___..__) (__.____)"
    line_title = _c(title.center(len(cloud_mid)), "1;36")
    info1 = _c(f"Time: {now} | OS: {osname}", "2;37")
    info2 = _c(f"AWS: profile={profile}, region={region}", "2;37")
    info3 = _c(f"LLM: provider={provider}", "2;37")
    tip = _c("Tip: use --json for structured output; --dry-run to skip AWS", "33")
    art = [
        _c(cloud_top.center(width), "36"),
        _c(cloud_mid.center(width), "36"),
        _c(cloud_bot.center(width), "36"),
        line_title.center(width),
        info1.center(width),
        info2.center(width),
        info3.center(width),
        tip.center(width),
    ]
    return "\n".join(art)


if __name__ == "__main__":
    raise SystemExit(main())

