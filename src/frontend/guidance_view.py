"""Shared compact and detailed presentation for evidence guidance."""

import tkinter as tk

_LABELS = {
    "conditional_caution": "사용 조건 확인",
    "complement": "보습 보완",
    "skin_care": "피부 타입별 관리",
    "usage": "사용법",
}
_EVIDENCE_LABELS = {
    "professional_guidance": "전문기관 지침",
    "expert_consensus": "전문가 합의",
    "formulation_trial": "제형 시험",
    "review": "종설·성분 역할",
}


def show_guidance_summary(parent, entries, open_details):
    if not entries:
        return None
    panel = tk.Frame(parent, bg="#E8F4EF", padx=10, pady=5)
    tk.Button(
        panel, text="안내 상세 보기", command=open_details, relief="flat", bg="#FFFFFF",
    ).pack(side="right", padx=(8, 0))
    tk.Label(
        panel, text=f"관련 참고 안내 {len(entries)}건", bg="#E8F4EF", fg="#245246",
        font=("Malgun Gothic", 9, "bold"),
    ).pack(anchor="w")
    titles = "  ·  ".join(
        f"{_LABELS[item['entry']['kind']]} — {item['entry']['title']}" for item in entries[:2]
    )
    tk.Label(
        panel, text=titles, bg="#E8F4EF", fg="#284F44", justify="left", wraplength=500,
    ).pack(anchor="w")
    return panel


def insert_guidance_details(widget, entries, product_labels):
    if not entries:
        return
    widget.insert("end", f"관련 참고 안내 ({len(entries)}건)\n", "h1")
    for match in entries:
        item = match["entry"]
        names = " / ".join(product_labels.get(value, value) for value in match["product_ids"])
        widget.insert("end", f"[{_LABELS[item['kind']]}] {item['title']}\n")
        if names:
            widget.insert("end", f"  관련 제품 · {names}\n")
        widget.insert("end", f"  적용 조건 · {item['condition']}\n  {item['message']}\n")
        widget.insert("end", f"  근거 유형 · {_EVIDENCE_LABELS[item['evidence_type']]}\n", "muted")
        for source in item["sources"]:
            widget.insert("end", f"  {source['title']} · {source['url']}\n", "muted")
        widget.insert("end", "\n")
