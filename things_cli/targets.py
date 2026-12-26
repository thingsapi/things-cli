"""Resolve and complete Things area, project and tag names."""

import unicodedata

import things as api


class TargetError(ValueError):
    """Raised when a target title or UUID cannot be resolved."""


def normalize_title(title):
    """Normalize a title for case- and diacritic-insensitive comparison."""
    decomposed = unicodedata.normalize("NFKD", title or "")
    return "".join(
        character for character in decomposed if not unicodedata.combining(character)
    ).casefold()


def _complete_titles(command, prefix, parsed_args):
    """Complete Things titles from the database for argcomplete."""
    database = getattr(parsed_args, "database", None)
    try:
        items = getattr(api, command)(filepath=database)
    except Exception:  # pylint: disable=broad-except
        return []
    titles = sorted({item["title"] for item in items if item.get("title")})
    return [title for title in titles if title.startswith(prefix)]


def complete_area_titles(prefix="", parsed_args=None, **_kwargs):
    """Complete area titles."""
    return _complete_titles("areas", prefix, parsed_args)


def complete_project_titles(prefix="", parsed_args=None, **_kwargs):
    """Complete project titles."""
    return _complete_titles("projects", prefix, parsed_args)


def complete_tag_titles(prefix="", parsed_args=None, **_kwargs):
    """Complete tag titles."""
    return _complete_titles("tags", prefix, parsed_args)


def resolve_target(value, command, database, label):
    """Resolve a title or UUID to the matching Things UUID."""
    items = getattr(api, command)(filepath=database)
    if any(item.get("uuid") == value for item in items):
        return value
    wanted = normalize_title(value)
    exact = [item for item in items if normalize_title(item.get("title", "")) == wanted]
    if len(exact) == 1:
        return exact[0]["uuid"]
    if len(exact) > 1:
        lines = [f'Multiple {label.lower()}s match "{value}", use a UUID:']
        for item in exact:
            lines.append(f"  {item['title']} ({item['uuid']})")
        raise TargetError("\n".join(lines))
    lines = [f"{label} not found: {value}"]
    if items:
        lines.append(f"Available {command}:")
        for item in sorted(items, key=lambda entry: normalize_title(entry["title"])):
            lines.append(f"  {item['title']} ({item['uuid']})")
    raise TargetError("\n".join(lines))
