"""Local classroom storage. Only the app's own data directory is writable."""
import hashlib
import json
import os
import secrets
import shutil
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook


def stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def validate(state):
    for key in ("classes", "students", "records"):
        if not isinstance(state.get(key), list):
            raise ValueError("数据格式错误")
    if not all(isinstance(c, str) for c in state["classes"]):
        raise ValueError("班级格式错误")
    ids = set()
    for student in state["students"]:
        if not all(isinstance(student.get(k), str) for k in ("nm", "cls", "id")):
            raise ValueError("学生格式错误")
        if student["id"] in ids or type(student.get("pts")) not in (int, float):
            raise ValueError("编号重复或分数错误")
        ids.add(student["id"])
    if not all(isinstance(row, dict) for row in state["records"]):
        raise ValueError("积分记录错误")
    return state


def rows(path):
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        for row in book.active.iter_rows(max_col=3, values_only=True):
            yield tuple("" if x is None else str(x).strip() for x in row)
    finally:
        book.close()


def append(sheet, values):
    sheet.append(values)
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = "s"


class Classroom:
    def __init__(self, root):
        self.root = Path(root)
        self.folder = self.root / "data"
        self.folder.mkdir(exist_ok=True)
        self.file = self.folder / "store.json"
        self.seen = None

    def read(self):
        if not self.file.exists():
            return dict(classes=[], students=[], records=[], demo=False)
        return validate(json.loads(self.file.read_text(encoding="utf-8-sig")))

    def save(self, state):
        encoded = json.dumps(validate(state), ensure_ascii=False, allow_nan=False)
        temp = self.folder / ("save-" + secrets.token_hex(8) + ".tmp")
        try:
            with temp.open("x", encoding="utf8") as out:
                out.write(encoded)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp, self.file)
        finally:
            temp.unlink(missing_ok=True)

    def backups(self):
        return sorted(self.folder.glob("roster-*.json"))

    def backup(self):
        if not self.file.exists():
            return ""
        target = self.folder / ("roster-" + stamp() + ".json")
        shutil.copyfile(self.file, target)
        for older in self.backups()[:-5]:
            older.unlink()
        return target.name

    def restore(self):
        if not self.backups():
            return dict(ok=False, err="暂无名单备份")
        file = self.backups()[-1]
        state = validate(json.loads(file.read_text(encoding="utf-8-sig")))
        self.backup()
        self.save(state)
        self.seen = self.signature()
        return dict(ok=True, backup=file.name)

    def signature(self):
        paths = [self.root / "学生名单.xlsx", *sorted((self.root / "学生名单").glob("*.xlsx"))]
        return [(p, p.stat().st_mtime_ns) for p in paths
                if p.is_file() and not p.name.startswith("~$")]

    def sync(self):
        signature = self.signature()
        state = self.read()
        known = {(s["cls"], s["nm"]) for s in state["students"]}
        added = 0
        for path, _ in signature:
            data = iter(rows(path))
            head = next(data, ("", "", ""))
            if "姓名" not in head:
                continue
            default = path.stem.removesuffix("学生名单").strip()
            for row in data:
                name = row[head.index("姓名")]
                cls = row[head.index("班级")] if "班级" in head else default
                if not cls or cls == "学生名单" or not name or (cls, name) in known:
                    continue
                score = row[head.index("积分")] if "积分" in head else ""
                if cls not in state["classes"]:
                    state["classes"].append(cls)
                state["students"].append(dict(id="s"+secrets.token_hex(10), nm=name,
                                              cls=cls, pts=float(score or 0)))
                known.add((cls, name))
                added += 1
        backup = ""
        if added:
            backup = self.backup()
            self.save(state)
        self.seen = signature
        return dict(sync=dict(added=added, removed=0, backup=backup,
                              time=datetime.now().strftime("%H:%M:%S")))

    def quiz(self):
        file = self.root / "题库.xlsx"
        items = []
        if file.exists():
            for q, a, cat in rows(file):
                if not q or q == "题目":
                    continue
                key = hashlib.sha256(json.dumps([q, a, cat]).encode()).hexdigest()[:20]
                items.append(dict(q=q, a=a, cat=cat or "未分类", id=key))
        return dict(items=items, cats=sorted({i["cat"] for i in items}), total=len(items))

    def export(self):
        state = self.read()
        book = Workbook()
        scores = book.active
        scores.title = "学生积分"
        append(scores, ["班级", "姓名", "积分"])
        for s in state["students"]:
            append(scores, [s["cls"], s["nm"], s["pts"]])
        records = book.create_sheet("积分流水")
        append(records, ["时间", "班级", "姓名", "变动", "原因"])
        for r in state["records"]:
            when = datetime.fromtimestamp(r["ts"]/1000) if r.get("ts") else ""
            append(records, [when, *[r.get(k, "") for k in ("cls", "nm", "d", "r")]])
        folder = self.root / "导出"
        folder.mkdir(exist_ok=True)
        file = folder / ("积分-" + stamp() + ".xlsx")
        book.save(file)
        return dict(ok=True, file=file.name)
