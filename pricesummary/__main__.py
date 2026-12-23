"""命令行入口：python3 -m pricesummary data/600519.csv --name 贵州茅台"""

import argparse
import sys
from pathlib import Path

from .analysis import analyze, format_report, load_csv, write_svg


def main(argv=None):
    parser = argparse.ArgumentParser(description="读取历史日线 CSV，计算涨跌幅、均线和最大回撤（只做学习，不构成投资建议）")
    parser.add_argument("csv", nargs="+", help="一个或多个 CSV 文件，列为 date,open,high,low,close,volume")
    parser.add_argument("--name", action="append", default=[], help="对应的名称，可重复给出，顺序与 CSV 一致")
    parser.add_argument("--out", default=None, help="输出目录；给出后会写报告文本和 SVG 折线图")
    args = parser.parse_args(argv)

    reports = []
    for i, path in enumerate(args.csv):
        name = args.name[i] if i < len(args.name) else Path(path).stem
        try:
            rows = load_csv(path)
        except (OSError, ValueError) as err:
            print(f"读取失败 {path}: {err}", file=sys.stderr)
            return 1
        result = analyze(rows)
        text = format_report(name, result)
        reports.append(text)
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            stem = Path(path).stem
            (out / f"{stem}-report.txt").write_text(text + "\n", encoding="utf-8")
            write_svg(out / f"{stem}-chart.svg", name, result)
    print("\n\n".join(reports))
    return 0


if __name__ == "__main__":
    sys.exit(main())
