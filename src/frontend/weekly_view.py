"""Scrollable weekly cards and optional per-product routine settings."""

import tkinter as tk
from tkinter import messagebox, ttk

from src.backend.routine import DAY_ORDER, TIME_ORDER

_DAYS = dict(zip(DAY_ORDER, "월화수목금토일"))
_TIMES = {"am": "아침", "pm": "저녁"}
_BG = "#F8F6F0"


def show_weekly_plan(parent, plan, labels, preferences, priorities, edit):
    bar = ttk.Frame(parent, padding=(6, 4))
    bar.pack(fill="x")
    ttk.Button(bar, text="루틴 설정", command=edit).pack(side="right")
    ttk.Label(bar, text="자동 일정 초안 · 제품 안내와 피부 반응을 우선하세요").pack(side="left")

    holder = ttk.Frame(parent)
    holder.pack(fill="both", expand=True)
    canvas = tk.Canvas(holder, bg=_BG, highlightthickness=0)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
    scrollbar.pack(side="right", fill="y")
    canvas.configure(yscrollcommand=scrollbar.set)
    body = tk.Frame(canvas, bg=_BG, padx=8, pady=5)
    window = canvas.create_window((0, 0), window=body, anchor="nw")
    body.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))

    def wheel(event):
        canvas.yview_scroll(-int(event.delta / 120), "units")

    canvas.bind("<MouseWheel>", wheel)

    def card(container, title, lines, background="#FFFFFF"):
        frame = tk.Frame(container, bg=background, padx=9, pady=7)
        heading = tk.Label(frame, text=title, font=("Malgun Gothic", 10, "bold"), bg=background, anchor="w")
        heading.pack(fill="x")
        heading.bind("<MouseWheel>", wheel)
        frame.bind("<MouseWheel>", wheel)
        for line in lines:
            label = tk.Label(frame, text=line, bg=background, justify="left", anchor="w", wraplength=180)
            label.pack(fill="x", pady=(2, 0))
            label.bind("<Configure>", lambda event: event.widget.configure(wraplength=max(30, event.width - 5)))
            label.bind("<MouseWheel>", wheel)
        return frame

    warnings = [f"{labels[pid]} · {reason}" for pid, reason in plan["problems"].items()]
    if warnings or priorities:
        card(body, "먼저 확인할 사항", warnings + priorities, "#FFF0D9").pack(fill="x", pady=(0, 6))
    daily = {(slot["days"][0], slot["time"]): slot["product_ids"] for slot in plan["slots"]}
    common = {}
    for time in TIME_ORDER:
        rows = [daily.get((day, time), []) for day in DAY_ORDER]
        common[time] = [pid for pid in rows[0] if all(pid in row for row in rows)]
    if any(common.values()):
        lines = [
            f"{_TIMES[time]} · {labels[pid]}"
            for time in TIME_ORDER for pid in common[time]
        ]
        card(body, "매일 공통 초안 · 실제 사용 빈도는 제품 안내를 확인하세요", lines, "#E6F4EE").pack(
            fill="x", pady=(0, 6)
        )
    calendar = tk.Frame(body, bg=_BG)
    calendar.pack(fill="x")
    days = []
    for day in DAY_ORDER:
        column = tk.Frame(calendar, bg=_BG)
        days.append(column)
        tk.Label(column, text=f"{_DAYS[day]}요일", bg=_BG, font=("Malgun Gothic", 10, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        for time in TIME_ORDER:
            ids = daily.get((day, time), [])
            lines = [
                f"{step}. {labels[pid]}" + (" · 공통" if pid in common[time] else "")
                + (" · 내 설정" if preferences.get(pid) else "")
                for step, pid in enumerate(ids, 1)
            ]
            card(column, _TIMES[time], lines or ["계획 없음"], "#EAF6F1" if time == "am" else "#FCEDE6").grid(
                row=1, column=TIME_ORDER.index(time), sticky="nsew", padx=2, pady=(3, 0)
            )
            column.columnconfigure(TIME_ORDER.index(time), weight=1, uniform="session")

    def layout(event):
        canvas.itemconfigure(window, width=event.width)
        columns = 4 if event.width >= 1000 else (2 if event.width >= 620 else 1)
        if getattr(calendar, "active_columns", None) == columns:
            return
        calendar.active_columns = columns
        for index in range(4):
            calendar.columnconfigure(index, weight=int(index < columns), uniform="day")
        for index, column in enumerate(days):
            column.grid(row=index // columns, column=index % columns, sticky="nsew", padx=3, pady=4)

    canvas.bind("<Configure>", layout)
    notes = []
    if plan["unknown_time"]:
        notes.append(f"시간대 근거 미확인 {len(plan['unknown_time'])}개 · 시간대는 일정 초안 또는 내 설정입니다.")
    for key, title in (("alternatives", "교체 후보"), ("excluded", "루틴 제외")):
        if plan[key]:
            notes.append(f"{title} · " + ", ".join(labels[pid] for pid in plan[key]))
    notes.append("번호는 기본 표시 순서입니다. 같은 유형은 기본적으로 한 슬롯에 하나씩 두고 번갈아 표시합니다.")
    notes.append("보습 크림은 가능한 경우 저녁에 두며, 유사 활성 제품의 요일 간격은 초안의 배치 기준입니다.")
    card(body, "배치 메모", notes).pack(fill="x", pady=(6, 0))


def edit_preferences(parent, labels, preferences, save, register):
    dialog = tk.Toplevel(parent)
    register(dialog)
    dialog.title("루틴 설정")
    dialog.transient(parent.winfo_toplevel())
    dialog.grab_set()
    frame = ttk.Frame(dialog, padding=16)
    frame.pack(fill="both", expand=True)
    product_ids = list(labels)
    products = ttk.Combobox(frame, state="readonly", values=list(labels.values()), width=46)
    products.pack(fill="x")
    included = tk.BooleanVar(value=True)
    ttk.Checkbutton(frame, text="루틴에 포함", variable=included).pack(anchor="w", pady=4)
    time = ttk.Combobox(frame, state="readonly", values=("자동 시간대", "아침", "저녁"))
    time.pack(anchor="w")
    count = ttk.Combobox(frame, state="readonly", values=("자동 횟수", *range(1, 8)))
    count.pack(anchor="w", pady=4)
    ttk.Label(frame, text="희망 요일 · 횟수도 지정하면 선택 요일 중에서 배치합니다.").pack(anchor="w")
    day_bar = ttk.Frame(frame)
    day_bar.pack(fill="x")
    days = {day: tk.BooleanVar() for day in DAY_ORDER}
    for day, variable in days.items():
        ttk.Checkbutton(day_bar, text=_DAYS[day], variable=variable).pack(side="left")

    def select(_event=None):
        setting = preferences.get(product_ids[products.current()], {})
        included.set(setting.get("included", True))
        time.current((None, *TIME_ORDER).index(setting.get("time")))
        count.current(setting.get("weekly_count") or 0)
        for day, variable in days.items():
            variable.set(day in setting.get("days", []))

    def apply(reset=False):
        updated = {} if reset else preferences.copy()
        if not reset:
            pid = product_ids[products.current()]
            fields = {
                "included": None if included.get() else False,
                "time": (None, *TIME_ORDER)[time.current()],
                "weekly_count": count.current() or None,
                "days": [day for day, variable in days.items() if variable.get()],
            }
            setting = {key: value for key, value in fields.items() if value is not None and value != []}
            if setting:
                updated[pid] = setting
            else:
                updated.pop(pid, None)
        try:
            save(updated)
        except (ValueError, OSError):
            messagebox.showerror("루틴 설정", "설정을 저장하지 못했습니다. 기존 계획을 유지합니다.", parent=dialog)
            return
        dialog.destroy()

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(10, 0))
    ttk.Button(
        buttons, text="이 제품 설정 저장", command=apply, state="normal" if product_ids else "disabled",
    ).pack(side="right")
    ttk.Button(buttons, text="기본 추천으로 초기화", command=lambda: apply(True)).pack(side="left")
    products.bind("<<ComboboxSelected>>", select)
    if product_ids:
        products.current(0)
        select()
