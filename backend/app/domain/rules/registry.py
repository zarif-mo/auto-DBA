"""Rule registry for automatic rule discovery."""

import importlib
import inspect
import pkgutil
from typing import cast

from app.domain.rules.base import Rule, RuleMetadata


class RuleRegistry:
    """Maintains available rules and their metadata."""

    def __init__(self) -> None:
        self._rules: dict[str, Rule] = {}

    def register(self, rule: Rule) -> None:
        """Register a rule instance, detecting duplicate identifiers."""
        identifier = rule.metadata.identifier
        if identifier in self._rules:
            msg = f"Duplicate rule identifier: {identifier}"
            raise ValueError(msg)
        self._rules[identifier] = rule

    def get(self, identifier: str) -> Rule | None:
        return self._rules.get(identifier)

    def all_rules(self) -> list[Rule]:
        """Return rules in deterministic order."""
        return sorted(self._rules.values(), key=lambda r: r.metadata.identifier)

    def rules_by_category(self) -> list[Rule]:
        """Return rules ordered by category priority then identifier."""
        from app.domain.rules.base import CATEGORY_ORDER

        category_index = {cat: idx for idx, cat in enumerate(CATEGORY_ORDER)}

        def sort_key(rule: Rule) -> tuple[int, str]:
            cat_idx = category_index.get(rule.metadata.category, 999)
            return (cat_idx, rule.metadata.identifier)

        return sorted(self._rules.values(), key=sort_key)

    @property
    def metadata_list(self) -> list[RuleMetadata]:
        return [r.metadata for r in self.all_rules()]


def discover_rules(package_name: str = "app.domain.rules.implementations") -> RuleRegistry:
    """Discover and register all rules from the implementations package."""
    registry = RuleRegistry()
    try:
        package = importlib.import_module(package_name)
    except ModuleNotFoundError:
        return registry

    if not hasattr(package, "__path__"):
        return registry

    for module_info in pkgutil.iter_modules(package.__path__):
        if module_info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{package_name}.{module_info.name}")
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if (
                hasattr(obj, "metadata")
                and hasattr(obj, "evaluate")
                and obj.__module__ == module.__name__
            ):
                try:
                    instance = obj()
                    registry.register(cast(Rule, instance))
                except TypeError:
                    continue
    return registry
