"""Offline generator for subscription-specific synthetic cost reports."""
import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

MONTH = r"[0-9]{4}-(0[1-9]|1[0-2])"
SLUG = r"[a-z0-9][a-z0-9-]{0,63}"
AMOUNT = r"[0-9]{1,12}(\.[0-9]{1,2})?"


def read_rows(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src)
        if reader.fieldnames != fields:
            raise ValueError(f"{path.name}: expected columns {', '.join(fields)}")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path.name}:{reader.line_num}: malformed row")
            yield {key: value.strip() for key, value in row.items()}


def validate_slug(value):
    if not re.fullmatch(SLUG, value):
        raise ValueError("Invalid subscription ID or owner alias")


def to_cents(value):
    if not re.fullmatch(AMOUNT, value):
        raise ValueError("Expected a nonnegative cost with up to two decimal places")
    whole, _, fractional = value.partition(".")
    return int(whole) * 100 + int(fractional.ljust(2, "0"))


def reports(month, costs, owners):
    if not re.fullmatch(MONTH, month):
        raise ValueError("Billing month must be YYYY-MM")
    routing = defaultdict(set)
    for row in read_rows(owners, ["subscription_id", "owner_alias"]):
        validate_slug(row["subscription_id"])
        validate_slug(row["owner_alias"])
        routing[row["subscription_id"]].add(row["owner_alias"])

    groups = defaultdict(lambda: defaultdict(int))
    for row in read_rows(costs, ["month", "subscription_id", "service", "cost_brl"]):
        sub, service = row["subscription_id"], row["service"]
        validate_slug(sub)
        if not re.fullmatch(MONTH, row["month"]) or not re.fullmatch(r"[^\x00-\x1f\x7f]{1,128}", service):
            raise ValueError("Invalid billing month or service name in input")
        cents = to_cents(row["cost_brl"])
        if row["month"] == month:
            groups[sub][service] += cents

    if not groups:
        raise ValueError(f"No cost rows for {month}")
    unresolved = [sub for sub in sorted(groups) if len(routing[sub]) != 1]
    if unresolved:
        raise ValueError("Missing or conflicting owners: " + ", ".join(unresolved))

    result = []
    for sub, services in sorted(groups.items()):
        ranking = sorted(services.items(), key=lambda pair: (-pair[1], pair[0]))
        top = ranking[:10]
        subtotal = sum(cents for _, cents in top)
        total = sum(services.values())
        result.append({
            "billing_month": month,
            "subscription_id": sub,
            "owner_alias": next(iter(routing[sub])),
            "currency": "BRL",
            "total_minor": total,
            "top_10_total_minor": subtotal,
            "other_minor": total - subtotal,
            "top_10": [{"service": name, "cost_minor": cents} for name, cents in top],
        })
    return result


def emit(output, payloads):
    # No output is created until all inputs and owner assignments have passed validation.
    # Refuse overwrites, so a rerun cannot silently replace a reviewed bundle.
    output.mkdir(exist_ok=False)
    for report in payloads:
        name = f'{report["billing_month"]}_{report["subscription_id"]}.json'
        with (output / name).open("x", encoding="utf-8", newline="\n") as dst:
            json.dump(report, dst, ensure_ascii=False, indent=2)
            dst.write("\n")


def main():
    parser = argparse.ArgumentParser(description="Generate local FinOps reports; never sends messages.")
    parser.add_argument("--month", required=True)
    parser.add_argument("--costs", required=True, type=Path)
    parser.add_argument("--owners", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        payloads = reports(args.month, args.costs, args.owners)
        emit(args.output, payloads)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"Error: {exc}\n")
    print(f"Generated {len(payloads)} local report(s). No messages were sent.")


if __name__ == "__main__":
    main()
