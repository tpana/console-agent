"""Prompt assembly for conditions A, B, C and D."""
import re

from .catalog import load as load_catalog
from .config import ROOT, load_config

P = ROOT / "prompts"


def _t(name: str) -> str:
    return (P / name).read_text()


def format_block(version: str) -> str:
    return _t("format.md").replace("{version}", version)


def _java_text_blocks(src: str) -> list[str]:
    """Contents of Java text blocks (\"\"\"...\"\"\"), with Java's incidental-indentation stripping."""
    out = []
    for raw in re.findall(r'"""\n(.*?)"""', src, flags=re.S):
        lines = raw.split("\n")
        # the closing delimiter line counts towards the common indentation
        indents = [len(l) - len(l.lstrip()) for l in lines if l.strip()] + [len(lines[-1])]
        cut = min(indents)
        out.append("\n".join(l[cut:] for l in lines))
    return out


def aicommand_system(version: str) -> str:
    """AI Command's system prompt, verbatim except for its output-format section."""
    builder = _java_text_blocks((P / "aicommand/AIRequestBuilder.java").read_text())
    reference = _java_text_blocks((P / "aicommand/MinecraftCommands.java").read_text())[0]
    head, tail = builder[0], builder[1]
    prompt = head + reference + tail
    marker = "【响应格式 — 只输出纯JSON】"
    assert marker in prompt, "AI Command prompt changed shape"
    return prompt[: prompt.index(marker)] + format_block(version)


def aicommand_user(request: str) -> str:
    return "请为以下请求生成 Minecraft 指令：\n" + request  # AIRequestBuilder.buildUserPrompt


def initial(condition: str, version: str, request: str) -> tuple[str, list[dict]]:
    """(system, messages) for the first model call."""
    if condition == "D":
        return aicommand_system(version), [{"role": "user", "content": aicommand_user(request)}]
    system = _t("system_abc.md").replace("{version}", version).replace("{format}", format_block(version))
    if condition == "A":
        user = _t("user_a.md")
    else:  # B and C share the grounded prompt
        cat = load_catalog(version).grounding(request, load_config()["retrieval_token_budget"])
        user = _t("user_b.md").replace("{catalog}", cat)
    return system, [{"role": "user", "content": user.replace("{version}", version).replace("{request}", request)}]


def lookup_followup(results: list[tuple[str, str]], rounds_left: int) -> str:
    body = "\n".join(f"> {c}\n{o}" for c, o in results)
    return _t("lookup_result.md").replace("{results}", body).replace("{rounds_left}", str(rounds_left))


def retry_followup(errors: list[tuple[str, str]]) -> str:
    body = "\n".join(f"> {c}\n{o}" for c, o in errors)
    return _t("retry_c.md").replace("{errors}", body)
