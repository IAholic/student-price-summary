"""读取日线 CSV，计算每日涨跌幅、移动平均线、区间统计和最大回撤，并画 SVG 折线图。"""

import csv
from pathlib import Path


def load_csv(path):
    """读入 CSV，返回按日期升序排列的列表，每项是 dict。"""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        needed = {"date", "close"}
        missing = needed - set(reader.fieldnames or [])
        if missing:
            raise ValueError("缺少列: " + ", ".join(sorted(missing)))
        for line_no, rec in enumerate(reader, start=2):
            try:
                row = {
                    "date": rec["date"].strip(),
                    "close": float(rec["close"]),
                }
            except (TypeError, ValueError):
                raise ValueError(f"第 {line_no} 行的收盘价不是数字")
            for key in ("open", "high", "low", "volume"):
                value = (rec.get(key) or "").strip()
                row[key] = float(value) if value else None
            rows.append(row)
    if not rows:
        raise ValueError("文件里没有数据行")
    rows.sort(key=lambda r: r["date"])
    dates = [r["date"] for r in rows]
    if len(set(dates)) != len(dates):
        raise ValueError("有重复的日期")
    return rows


def daily_changes(closes):
    """每日涨跌幅（百分比）。第一天没有前一天，记为 None。"""
    changes = [None]
    for prev, cur in zip(closes, closes[1:]):
        changes.append((cur / prev - 1) * 100 if prev else None)
    return changes


def moving_average(values, window):
    """简单移动平均。前 window-1 个位置数据不够，记为 None。"""
    if window <= 0:
        raise ValueError("窗口必须是正整数")
    out = []
    for i in range(len(values)):
        if i + 1 < window:
            out.append(None)
        else:
            out.append(sum(values[i + 1 - window : i + 1]) / window)
    return out


def max_drawdown(closes):
    """最大回撤：从之前某个最高收盘价跌到之后最低收盘价的最大跌幅。

    返回 (回撤百分比, 高点下标, 低点下标)。一直上涨时回撤为 0。
    """
    peak_i = 0
    best = (0.0, 0, 0)
    for i, price in enumerate(closes):
        if price > closes[peak_i]:
            peak_i = i
        dd = (price / closes[peak_i] - 1) * 100
        if dd < best[0]:
            best = (dd, peak_i, i)
    return best


def analyze(rows, windows=(5, 10, 20)):
    closes = [r["close"] for r in rows]
    changes = daily_changes(closes)
    mas = {w: moving_average(closes, w) for w in windows}
    valid = [(c, r["date"]) for c, r in zip(changes, rows) if c is not None]
    up = sum(1 for c, _ in valid if c > 0)
    down = sum(1 for c, _ in valid if c < 0)
    flat = len(valid) - up - down
    dd, hi, lo = max_drawdown(closes)
    high_i = max(range(len(closes)), key=lambda i: closes[i])
    low_i = min(range(len(closes)), key=lambda i: closes[i])
    return {
        "rows": rows,
        "changes": changes,
        "mas": mas,
        "windows": tuple(windows),
        "first": rows[0],
        "last": rows[-1],
        "period_change": (closes[-1] / closes[0] - 1) * 100,
        "up": up,
        "down": down,
        "flat": flat,
        "best_day": max(valid) if valid else None,
        "worst_day": min(valid) if valid else None,
        "high": (rows[high_i]["date"], closes[high_i]),
        "low": (rows[low_i]["date"], closes[low_i]),
        "drawdown": dd,
        "drawdown_from": rows[hi]["date"],
        "drawdown_to": rows[lo]["date"],
        "drawdown_peak": closes[hi],
        "drawdown_bottom": closes[lo],
    }


def _fmt(value, digits=2):
    return "-" if value is None else f"{value:.{digits}f}"


def format_report(name, res):
    lines = []
    lines.append(f"{name}：{res['first']['date']} 至 {res['last']['date']}，共 {len(res['rows'])} 个交易日")
    lines.append(f"区间涨跌：{_fmt(res['first']['close'])} -> {_fmt(res['last']['close'])}，{_fmt(res['period_change'])}%")
    lines.append(f"上涨 {res['up']} 天，下跌 {res['down']} 天，平盘 {res['flat']} 天")
    if res["best_day"]:
        lines.append(f"单日最大涨幅：{res['best_day'][1]}，{_fmt(res['best_day'][0])}%")
        lines.append(f"单日最大跌幅：{res['worst_day'][1]}，{_fmt(res['worst_day'][0])}%")
    lines.append(f"最高收盘：{res['high'][0]}，{_fmt(res['high'][1])}；最低收盘：{res['low'][0]}，{_fmt(res['low'][1])}")
    lines.append(
        f"最大回撤：{_fmt(res['drawdown'])}%，从 {res['drawdown_from']} 的 {_fmt(res['drawdown_peak'])} "
        f"到 {res['drawdown_to']} 的 {_fmt(res['drawdown_bottom'])}"
    )
    last_ma = "，".join(f"MA{w} {_fmt(res['mas'][w][-1])}" for w in res["windows"])
    lines.append(f"最后一天的均线：{last_ma}")
    lines.append("")
    header = ["日期", "收盘", "涨跌幅%"] + [f"MA{w}" for w in res["windows"]]
    lines.append("  ".join(f"{h:>10}" for h in header))
    for i, row in enumerate(res["rows"]):
        cells = [row["date"], _fmt(row["close"]), _fmt(res["changes"][i])]
        cells += [_fmt(res["mas"][w][i]) for w in res["windows"]]
        lines.append("  ".join(f"{c:>10}" for c in cells))
    lines.append("")
    lines.append("以上只是对历史数据的统计，不构成投资建议。")
    return "\n".join(lines)


def write_svg(path, name, res, width=900, height=420):
    """画收盘价和均线的折线图，只用字符串拼 SVG，不依赖画图库。"""
    rows = res["rows"]
    series = [("收盘", [r["close"] for r in rows], "#1f4e79")]
    colors = {5: "#e07a1f", 10: "#2e8b57", 20: "#b03a5b"}
    for w in res["windows"]:
        series.append((f"MA{w}", res["mas"][w], colors.get(w, "#777777")))
    values = [v for _, ys, _ in series for v in ys if v is not None]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - pad, hi + pad
    left, right, top, bottom = 70, 20, 50, 50
    plot_w = width - left - right
    plot_h = height - top - bottom
    n = len(rows)

    def x(i):
        return left + (plot_w * i / (n - 1) if n > 1 else plot_w / 2)

    def y(v):
        return top + plot_h * (hi - v) / (hi - lo)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="white"/>',
        f'<text x="{left}" y="26" font-size="16">{_escape(name)} 收盘价与均线（{rows[0]["date"]} 至 {rows[-1]["date"]}）</text>',
    ]
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        yy = y(v)
        parts.append(f'<line x1="{left}" y1="{yy:.1f}" x2="{width - right}" y2="{yy:.1f}" stroke="#e0e0e0"/>')
        parts.append(f'<text x="{left - 8}" y="{yy + 4:.1f}" text-anchor="end">{v:.2f}</text>')
    ticks = sorted({0, n // 4, n // 2, 3 * n // 4, n - 1})
    for i in ticks:
        parts.append(f'<text x="{x(i):.1f}" y="{height - bottom + 20}" text-anchor="middle">{rows[i]["date"][5:]}</text>')
    legend_x = left
    for label, ys, color in series:
        pts = [f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(ys) if v is not None]
        if pts:
            parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{" ".join(pts)}"/>')
        parts.append(f'<line x1="{legend_x}" y1="{height - 12}" x2="{legend_x + 22}" y2="{height - 12}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{legend_x + 26}" y="{height - 8}">{label}</text>')
        legend_x += 90
    parts.append("</svg>")
    Path(path).write_text("\n".join(parts) + "\n", encoding="utf-8")


def _escape(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
