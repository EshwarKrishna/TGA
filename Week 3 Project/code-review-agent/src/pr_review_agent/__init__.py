"""PR review agent: a multi-agent code reviewer built with LangGraph."""


def main() -> None:
    from .cli import main as cli_main
    cli_main()
