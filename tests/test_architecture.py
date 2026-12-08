"""Reglas de arquitectura comprobadas sobre los imports reales del paquete.

1. Regla de dependencia hexagonal: los imports apuntan hacia adentro.
2. Sin capacidad de envío: ningún módulo importa bibliotecas de red, correo o
   ejecución de procesos. Es una lista de imports prohibidos, no una prueba
   formal: detecta el descuido, no la mala intención.
"""
import ast
import re

from helpers import REPO

PACKAGE = REPO / "quotecompare"

FORBIDDEN_MODULES = {
    "smtplib", "email", "imaplib", "poplib", "ftplib", "telnetlib", "socket", "ssl",
    "http", "urllib", "xmlrpc", "asyncio", "subprocess", "multiprocessing", "webbrowser",
    "requests", "httpx", "aiohttp", "urllib3", "websockets", "anthropic", "openai", "boto3",
}
DOMAIN_ALLOWED_STDLIB = {"__future__", "dataclasses", "decimal", "enum", "hashlib", "typing"}


def imported_modules(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: usa import relativo; se esperan imports absolutos"
            yield node.module


def modules_in(layer):
    return sorted((PACKAGE / layer).glob("*.py"))


def test_package_has_the_three_layers():
    for layer in ("domain", "application", "adapters"):
        assert modules_in(layer), f"falta la capa {layer}"


def test_domain_imports_only_itself_and_a_few_stdlib_modules():
    for path in modules_in("domain"):
        for module in imported_modules(path):
            if module.startswith("quotecompare"):
                assert module.startswith("quotecompare.domain"), f"{path.name} importa {module}"
            else:
                assert module.split(".")[0] in DOMAIN_ALLOWED_STDLIB, f"{path.name} importa {module}"


def test_application_does_not_know_any_adapter():
    for path in modules_in("application"):
        for module in imported_modules(path):
            if module.startswith("quotecompare"):
                assert module.startswith(("quotecompare.domain", "quotecompare.application")), (
                    f"{path.name} importa {module}"
                )


def test_adapters_depend_on_the_core_not_on_each_other_or_the_cli():
    for path in modules_in("adapters"):
        for module in imported_modules(path):
            if module.startswith("quotecompare"):
                assert module.startswith(("quotecompare.domain", "quotecompare.application")), (
                    f"{path.name} importa {module}"
                )


def test_no_module_can_send_anything():
    for path in sorted(PACKAGE.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        for module in imported_modules(path):
            assert module.split(".")[0] not in FORBIDDEN_MODULES, f"{path.name} importa {module}"
        assert not re.search(r"\bos\.(system|popen|exec\w*|spawn\w*)\b", source), path.name


def test_demo_script_does_not_call_network_or_mail_tools():
    script = (REPO / "demo.sh").read_text(encoding="utf-8")
    assert not re.search(r"\b(curl|wget|sendmail|mailx?|mutt|nc|ssh|scp|ftp)\b", script)
