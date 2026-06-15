#!/usr/bin/env python3
"""Generate Smart Data Crafter database assets from a SQLite DB and business context."""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATABASES_DIR = ROOT_DIR / "data" / "databases"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a database folder with the companion files this project expects "
            "from a SQLite .db file and business context."
        )
    )
    parser.add_argument(
        "--db-name",
        help="Database folder name and target SQLite filename base, for example 'crm_db'.",
    )
    parser.add_argument(
        "--db-path",
        required=True,
        help="Path to the source SQLite .db file.",
    )
    parser.add_argument(
        "--business-context-file",
        help="Path to a text file that contains the business context.",
    )
    parser.add_argument(
        "--business-context-text",
        help="Business context as inline text.",
    )
    parser.add_argument(
        "--database-root",
        default=str(DEFAULT_DATABASES_DIR),
        help="Root directory that contains per-database folders.",
    )
    parser.add_argument(
        "--target-dir",
        help=(
            "Optional explicit database folder path to write into."
        ),
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite generated companion files if they already exist.",
    )
    return parser.parse_args()


def resolve_target_dir(
    *,
    db_name: str | None,
    database_root: Path | None,
    target_dir: Path | None,
) -> tuple[str, Path]:
    if target_dir is not None:
        resolved_target_dir = target_dir.expanduser().resolve()
        resolved_db_name = (db_name or resolved_target_dir.name).strip()
        if not resolved_db_name:
            raise ValueError("Could not determine db_name from --target-dir. Provide --db-name explicitly.")
        return resolved_db_name, resolved_target_dir

    if database_root is None:
        raise ValueError("database_root is required when target_dir is not provided.")

    resolved_db_name = (db_name or "").strip()
    if not resolved_db_name:
        raise ValueError("Provide --db-name when using --database-root.")
    return resolved_db_name, database_root.expanduser().resolve() / resolved_db_name


def load_business_context(args: argparse.Namespace) -> str:
    if args.business_context_text:
        return args.business_context_text.strip()

    if args.business_context_file:
        return Path(args.business_context_file).read_text(encoding="utf-8").strip()

    raise ValueError("Provide either --business-context-file or --business-context-text.")


def sqlite_tables(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()
    return [row[0] for row in rows]


def normalize_sqlite_type(raw_type: str) -> str:
    text = (raw_type or "").strip().upper()
    if not text:
        return "TEXT"
    for label in ("INT", "CHAR", "CLOB", "TEXT", "BLOB", "REAL", "FLOA", "DOUB", "NUMERIC", "DECIMAL", "BOOLEAN", "DATE", "DATETIME"):
        if label in text:
            if label == "INT":
                return "INTEGER"
            if label in {"CHAR", "CLOB", "TEXT"}:
                return "TEXT"
            if label == "FLOA":
                return "FLOAT"
            if label == "DOUB":
                return "DOUBLE"
            return label
    return text


def sample_column_values(conn: sqlite3.Connection, table_name: str, column_name: str, limit: int = 5) -> list[str]:
    quoted_table = f'"{table_name}"'
    quoted_column = f'"{column_name}"'
    query = (
        f"SELECT DISTINCT {quoted_column} "
        f"FROM {quoted_table} "
        f"WHERE {quoted_column} IS NOT NULL "
        f"ORDER BY {quoted_column} "
        f"LIMIT {limit}"
    )
    try:
        rows = conn.execute(query).fetchall()
    except sqlite3.Error:
        return []
    values: list[str] = []
    for (value,) in rows:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            values.append(text)
    return values


def build_table_description(
    table_name: str,
    primary_keys: list[str],
    foreign_keys: list[dict[str, str]],
) -> str:
    parts = [f"Table {table_name} contains records about {table_name.lower()}."]
    if primary_keys:
        joined = ", ".join(primary_keys)
        parts.append(f"Primary key: {joined}.")
    if foreign_keys:
        fk_bits = [
            f"{fk['from_column']} references {fk['to_table']}.{fk['to_column']}"
            for fk in foreign_keys
        ]
        parts.append("Foreign keys: " + ", ".join(fk_bits) + ".")
    return " ".join(parts)


def build_metadata(conn: sqlite3.Connection) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    for table_name in sqlite_tables(conn):
        pragma_rows = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        foreign_key_rows = conn.execute(f'PRAGMA foreign_key_list("{table_name}")').fetchall()

        primary_keys = [row[1] for row in pragma_rows if row[5] > 0]
        foreign_keys = [
            {
                "from_column": row[3],
                "to_table": row[2],
                "to_column": row[4],
            }
            for row in foreign_key_rows
        ]

        columns = []
        for row in pragma_rows:
            column_name = row[1]
            raw_type = row[2] or "TEXT"
            column_type = normalize_sqlite_type(raw_type)
            description = f"Column {column_name} stores {column_name.replace('_', ' ')} data."
            sample_values = []
            if column_type in {"TEXT", "DATE", "DATETIME"}:
                sample_values = sample_column_values(conn, table_name, column_name)
            if sample_values:
                description += f" Sample values: {', '.join(sample_values)}"

            columns.append(
                {
                    "name": column_name,
                    "type": column_type,
                    "description": description,
                    "not_null": "true" if row[3] else "false",
                    "default_value": "null" if row[4] is None else str(row[4]),
                    "is_primary_key": "true" if row[5] else "false",
                }
            )

        metadata[table_name] = {
            "description": build_table_description(table_name, primary_keys, foreign_keys),
            "columns": columns,
        }
    return metadata


def ensure_destination_db(source_db: Path, destination_db: Path) -> None:
    destination_db.parent.mkdir(parents=True, exist_ok=True)
    if source_db.resolve() == destination_db.resolve():
        return
    shutil.copy2(source_db, destination_db)


def write_text_file(path: Path, content: str, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        return
    path.write_text(content, encoding="utf-8")


def write_json_file(path: Path, payload: Any, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        return
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def generate_assets(
    db_name: str | None,
    source_db_path: Path,
    business_context: str,
    overwrite: bool,
    database_root: Path | None = None,
    target_dir: Path | None = None,
) -> Path:
    if source_db_path.suffix.lower() != ".db":
        raise ValueError(f"Expected a .db file, got: {source_db_path}")
    if not source_db_path.exists():
        raise FileNotFoundError(f"SQLite DB not found: {source_db_path}")

    resolved_db_name, resolved_target_dir = resolve_target_dir(
        db_name=db_name,
        database_root=database_root,
        target_dir=target_dir,
    )
    target_db_path = resolved_target_dir / f"{resolved_db_name}.db"
    ensure_destination_db(source_db_path, target_db_path)

    with sqlite3.connect(target_db_path) as conn:
        metadata = build_metadata(conn)

    write_text_file(resolved_target_dir / "business_context.txt", business_context.strip() + "\n", overwrite)
    write_json_file(resolved_target_dir / "metadata.json", metadata, overwrite)
    write_json_file(resolved_target_dir / "selected_tables.json", list(metadata.keys()), overwrite)
    
    print(f"✅ Generated assets for {resolved_db_name} in {resolved_target_dir}")
    print(f"   - Database: {target_db_path}")
    print(f"   - Tables: {len(metadata)}")
    print(f"   - Business context: {len(business_context)} chars")
    
    return resolved_target_dir


def main() -> int:
    args = parse_args()
    business_context = load_business_context(args)
    target_dir = generate_assets(
        db_name=args.db_name,
        source_db_path=Path(args.db_path).expanduser().resolve(),
        business_context=business_context,
        database_root=Path(args.database_root) if args.database_root else None,
        target_dir=Path(args.target_dir) if args.target_dir else None,
        overwrite=args.overwrite,
    )
    print(f"\n🎉 Database assets generated in: {target_dir}")
    print("\nNext steps:")
    print("1. Set your GROQ_API_KEY in .env")
    print("2. Run: python app.py")
    print("3. Visit: http://localhost:5000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())