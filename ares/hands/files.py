"""File system operations for Ares Hands."""

from datetime import datetime
import fnmatch
from pathlib import Path
import re
import shutil
from typing import Optional

from ares.hands.types import ToolResult

SKIP_SEARCH_DIRS = {".git", "venv", ".venv", "__pycache__", "node_modules", ".mypy_cache", ".pytest_cache", "dist", "build"}


def resolve_target_path(raw_path: str) -> Path:
    """Intelligently resolve paths, handling relative paths and LLM placeholder paths gracefully."""
    p = Path(raw_path.strip().strip("'\""))
    if not p.is_absolute():
        return (Path.cwd() / p).resolve()

    # If it is absolute, check if its parent or drive exists
    try:
        if not p.parent.exists():
            home = Path.home()
            # If path contains 'desktop' and user's real desktop exists, use real desktop
            if "desktop" in str(p).lower():
                user_desktop = home / "Desktop"
                if user_desktop.exists():
                    return (user_desktop / p.name).resolve()
            # If parent path is inaccessible or synthetic (like C:\Users\Username), fallback cleanly
            if p.name == Path.cwd().name:
                return Path.cwd().resolve()
            return (Path.cwd() / p.name).resolve()
    except Exception:
        return (Path.cwd() / p.name).resolve()

    return p.resolve()


def list_files(path: str = ".") -> ToolResult:
    """List directory contents with file names, types, sizes, and timestamps."""
    target = resolve_target_path(path)
    if not target.exists():
        return ToolResult(success=False, output="", error=f"Path not found: {target}")
    if not target.is_dir():
        return ToolResult(success=False, output="", error=f"Path is not a directory: {target}")

    entries = []
    try:
        for item in sorted(target.iterdir()):
            try:
                stat = item.stat()
                is_dir = item.is_dir()
                size_str = "<DIR>" if is_dir else f"{stat.st_size:,} bytes"
                mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
                entries.append(f"{mtime}  {size_str:>14}  {item.name}")
            except Exception:
                pass

        header = f"Directory listing of {target}:\n"
        listing = "\n".join(entries[:50])
        if len(entries) > 50:
            listing += f"\n... ({len(entries) - 50} more items)"

        return ToolResult(
            success=True,
            output=header + listing,
            data={"path": str(target), "count": len(entries)},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed listing files: {e}")


def search_files(query: str, path: str = ".", max_results: int = 25) -> ToolResult:
    """Recursively search for files/directories matching query name or glob."""
    target = resolve_target_path(path)
    if not target.exists() or not target.is_dir():
        return ToolResult(success=False, output="", error=f"Invalid search directory: {target}")

    pattern = f"*{query}*" if not ("*" in query or "?" in query) else query
    matches = []
    try:
        for p in target.rglob(pattern):
            try:
                rel = p.relative_to(target)
                matches.append(str(rel))
                if len(matches) >= max_results:
                    break
            except Exception:
                pass

        if not matches:
            return ToolResult(
                success=True,
                output=f"No files matching '{query}' found in {target}.",
                data={"matches": []},
            )

        summary = f"Found {len(matches)} match(es) for '{query}' in {target}:\n" + "\n".join(
            [f"- {m}" for m in matches]
        )
        return ToolResult(success=True, output=summary, data={"matches": matches})
    except Exception as e:
        return ToolResult(success=False, output="", error=f"File search failed: {e}")


def read_file(
    path: str,
    max_bytes: int = 25000,
    start_line: Optional[int] = None,
    end_line: Optional[int] = None,
    line_numbers: bool = False,
) -> ToolResult:
    """Read textual content of a file, optionally sliced by line range."""
    target = resolve_target_path(path)
    if not target.exists():
        return ToolResult(success=False, output="", error=f"File not found: {target}")
    if not target.is_file():
        return ToolResult(success=False, output="", error=f"Path is not a file: {target}")

    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            with open(target, "r", encoding=enc) as f:
                if start_line is not None or end_line is not None or line_numbers:
                    all_lines = f.read().splitlines()
                    total_lines = len(all_lines)
                    s_idx = max(1, int(start_line or 1))
                    e_idx = min(total_lines, int(end_line or total_lines))
                    if s_idx > total_lines and total_lines > 0:
                        return ToolResult(
                            success=False,
                            output="",
                            error=f"start_line {s_idx} exceeds file length ({total_lines} lines).",
                        )
                    sliced = all_lines[s_idx - 1 : e_idx]
                    if line_numbers or start_line is not None or end_line is not None:
                        formatted = "\n".join(f"{idx}: {line}" for idx, line in enumerate(sliced, start=s_idx))
                    else:
                        formatted = "\n".join(sliced)
                    if len(formatted) > max_bytes:
                        formatted = formatted[:max_bytes] + f"\n... [Truncated at {max_bytes} chars]"
                    return ToolResult(
                        success=True,
                        output=formatted,
                        data={"path": str(target), "encoding": enc, "total_lines": total_lines, "start_line": s_idx, "end_line": e_idx},
                    )

                content = f.read(max_bytes)
                truncated = f.read(1) != ""
                if truncated:
                    content += f"\n... [Truncated at {max_bytes} bytes]"
                return ToolResult(
                    success=True,
                    output=content,
                    data={"path": str(target), "encoding": enc, "size": target.stat().st_size},
                )
        except UnicodeDecodeError:
            continue
        except Exception as e:
            return ToolResult(success=False, output="", error=f"Failed reading file: {e}")

    return ToolResult(success=False, output="", error="Unable to decode file with standard encodings.")


def search_code(
    query: str,
    path: str = ".",
    file_pattern: str = "*",
    max_results: int = 30,
    regex: bool = False,
) -> ToolResult:
    """Search inside files for matching text or regex patterns (with file paths and line numbers)."""
    if not query:
        return ToolResult(success=False, output="", error="Search query cannot be empty.")

    target = resolve_target_path(path)
    if not target.exists():
        return ToolResult(success=False, output="", error=f"Invalid search path: {target}")

    try:
        pattern = re.compile(query if regex else re.escape(query), re.IGNORECASE if not regex else 0)
    except re.error as e:
        return ToolResult(success=False, output="", error=f"Invalid regex pattern: {e}")

    matches: list[str] = []
    limit = max(1, min(int(max_results), 100))

    files_to_scan = [target] if target.is_file() else []
    if target.is_dir():
        for p in target.rglob("*"):
            if any(part in SKIP_SEARCH_DIRS for part in p.parts):
                continue
            if p.is_file() and fnmatch.fnmatch(p.name, file_pattern):
                files_to_scan.append(p)

    for file_path in files_to_scan:
        try:
            if file_path.stat().st_size > 1_000_000:
                continue
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                for lineno, line in enumerate(f, 1):
                    if pattern.search(line):
                        rel = file_path.relative_to(target) if target.is_dir() else file_path.name
                        matches.append(f"{rel}:{lineno}: {line.rstrip()[:200]}")
                        if len(matches) >= limit:
                            break
        except Exception:
            continue
        if len(matches) >= limit:
            break

    if not matches:
        return ToolResult(
            success=True,
            output=f"No code matches for '{query}' in {target}.",
            data={"matches": []},
        )

    return ToolResult(
        success=True,
        output=f"Found {len(matches)} match(es) for '{query}' in {target}:\n" + "\n".join(matches),
        data={"matches": matches, "count": len(matches)},
    )


def patch_file(path: str, target: str, replacement: str, replace_all: bool = False) -> ToolResult:
    """Replace an exact target snippet inside an existing file with replacement text."""
    file_path = resolve_target_path(path)
    if not file_path.exists():
        return ToolResult(success=False, output="", error=f"File does not exist: {file_path}")
    if not file_path.is_file():
        return ToolResult(success=False, output="", error=f"Path is not a file: {file_path}")
    if not target:
        return ToolResult(success=False, output="", error="Target snippet cannot be empty.")

    try:
        original = file_path.read_text(encoding="utf-8")
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed reading file: {e}")

    count = original.count(target)
    if count == 0:
        return ToolResult(
            success=False,
            output="",
            error=f"Target snippet not found in '{file_path.name}'. Read the file first to verify exact text.",
        )
    if count > 1 and not replace_all:
        return ToolResult(
            success=False,
            output="",
            error=f"Target snippet appears {count} times in '{file_path.name}'. Provide more context or set replace_all=True.",
        )

    updated = original.replace(target, replacement) if replace_all else original.replace(target, replacement, 1)
    try:
        file_path.write_text(updated, encoding="utf-8")
        return ToolResult(
            success=True,
            output=f"Patched '{file_path.name}' ({count if replace_all else 1} occurrence(s) replaced).",
            data={"path": str(file_path), "replacements": count if replace_all else 1},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed writing patched file: {e}")


def create_file(path: str, content: str = "") -> ToolResult:
    """Create a new file with specified content."""
    target = resolve_target_path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        try:
            display_path = str(target.relative_to(Path.cwd()))
        except ValueError:
            display_path = str(target)
        return ToolResult(
            success=True,
            output=f"Created file '{display_path}' ({len(content)} characters written).",
            data={"path": str(target), "display_path": display_path, "bytes": len(content.encode('utf-8'))},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed to create file: {e}")


def edit_file(path: str, content: str, mode: str = "overwrite") -> ToolResult:
    """Edit or append to an existing file."""
    target = resolve_target_path(path)
    if not target.exists():
        return ToolResult(success=False, output="", error=f"File does not exist: {target}")

    try:
        write_mode = "a" if mode.lower() == "append" else "w"
        with open(target, write_mode, encoding="utf-8") as f:
            f.write(content)
        return ToolResult(
            success=True,
            output=f"Successfully updated '{target.name}' ({mode} mode, {len(content)} chars).",
            data={"path": str(target), "mode": mode},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed to edit file: {e}")


def move_file(source: str, destination: str) -> ToolResult:
    """Move or rename a file or directory."""
    src = resolve_target_path(source)
    dst = resolve_target_path(destination)

    if not src.exists():
        return ToolResult(success=False, output="", error=f"Source path does not exist: {src}")

    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return ToolResult(
            success=True,
            output=f"Moved '{src.name}' -> '{dst}'.",
            data={"source": str(src), "destination": str(dst)},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed to move path: {e}")


def delete_file(path: str) -> ToolResult:
    """Permanently delete a file or directory."""
    target = resolve_target_path(path)
    if not target.exists():
        return ToolResult(success=False, output="", error=f"Target path does not exist: {target}")

    try:
        if target.is_dir():
            shutil.rmtree(target)
            return ToolResult(
                success=True,
                output=f"Deleted directory: {target}",
                data={"path": str(target), "type": "directory"},
            )
        else:
            target.unlink()
            return ToolResult(
                success=True,
                output=f"Deleted file: {target}",
                data={"path": str(target), "type": "file"},
            )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed to delete path: {e}")
