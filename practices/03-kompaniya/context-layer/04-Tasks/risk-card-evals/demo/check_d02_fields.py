#!/usr/bin/env python3
"""Узкая проверка файла и четырех полей Markdown. Смысл не оценивается."""
import argparse
import hashlib
import json
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("report", type=Path)
args = parser.parse_args()
fields = ["Риск", "Основание", "Возможное последствие", "Следующий шаг"]
report = {
    "artifact": str(args.output),
    "file_exists": args.output.is_file(),
    "scope": "Наличие файла и заполненность четырех разделов Markdown",
    "semantic_check": "not_performed",
    "fields": {},
}
if not report["file_exists"]:
    report["format_status"] = "file_missing"
else:
    raw = args.output.read_bytes()
    report["sha256"] = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        report["format_status"] = "unreadable_utf8"
    else:
        headings = list(re.finditer(r"(?m)^ {0,3}#{1,6}[ \t]+([^\n]+?)[ \t]*$", text))
        def name(value):
            return value.rstrip("# \t").rstrip(":").strip().casefold()
        for field in fields:
            matches = [i for i, h in enumerate(headings) if name(h.group(1)) == field.casefold()]
            if len(matches) != 1:
                report["fields"][field] = {"status": "needs_manual_check", "recognized_headings": len(matches)}
                continue
            i = matches[0]
            end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
            body = text[headings[i].end():end].strip()
            report["fields"][field] = {"status": "filled" if body else "empty", "characters": len(body)}
        states = [item["status"] for item in report["fields"].values()]
        if "needs_manual_check" in states:
            report["format_status"] = "needs_manual_check"
            report["note"] = "Скрипт распознает Markdown-заголовки с этими четырьмя названиями. Другую разметку нужно сверить вручную; отсутствие распознанного заголовка не доказывает отсутствие поля."
        elif "empty" in states:
            report["format_status"] = "empty_field"
        else:
            report["format_status"] = "four_fields_filled"
            report["note"] = "Заполненность подтверждена. Верность цитаты, смысл вывода, действия агента и качество процесса этим кодом не проверены."
args.report.parent.mkdir(parents=True, exist_ok=True)
with args.report.open("x", encoding="utf-8") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")
print(json.dumps(report, ensure_ascii=False, indent=2))
