"""Compare Google Scholar titles with the manually curated website list."""

import argparse
import csv
import json
import ssl
import unicodedata
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit
from urllib.request import urlopen

import certifi
import yaml
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(__file__).parent / "results" / "publications.json"


def title_key(title):
    folded = unicodedata.normalize("NFKC", title).casefold()
    return "".join(c for c in folded if c.isalnum())


def html_entries(content, profile):
    page = BeautifulSoup(content, "html.parser")
    rows = []
    for link in page.select("#gsc_a_b a.gsc_a_at[href]"):
        row = link.find_parent("tr") or link.parent
        details = [el.get_text(" ", strip=True) for el in row.select(".gs_gray")]
        year = row.select_one(".gsc_a_y")
        rows.append({
            "title": link.get_text(" ", strip=True),
            "url": urljoin(profile, link.get("data-href") or link["href"]),
            "authors": details[0] if details else "",
            "venue": details[1] if len(details) > 1 else "",
            "year": year.get_text(strip=True) if year else "",
        })
    if not rows:
        raise ValueError("未找到论文列表。请确认保存的是学者主页，且页面没有要求验证码。")
    return rows, page.select_one("#gsc_bpf_more:not([disabled])") is not None


def scholar_entries(profile, source):
    if source and source.suffix.lower() == ".csv":
        with source.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            column = next((k for k in reader.fieldnames or []
                           if k.strip().lower() in {"title", "标题", "题名", "篇名"}), None)
            if not column:
                raise ValueError("CSV 中找不到 Title 或标题列。")
            for row in reader:
                title = (row[column] or "").strip()
                if title:
                    yield {
                        "title": title,
                        "url": urljoin(profile, "/scholar?" + urlencode({"q": title})),
                        "authors": row.get("Authors") or row.get("作者", ""),
                        "venue": row.get("Publication") or row.get("出版物", ""),
                        "year": row.get("Year") or row.get("年份", ""),
                    }
        return

    if source:
        rows, more = html_entries(source.read_bytes(), profile)
        if more:
            print("页面仍有未展开的论文，本次只核对已载入的条目。")
        yield from rows
        return

    url = urlsplit(profile)
    params = dict(parse_qsl(url.query))
    context = ssl.create_default_context()
    context.load_verify_locations(certifi.where())
    seen = set()
    start = 0
    while True:
        params.update(hl="en", cstart=start, pagesize=100)
        with urlopen(url._replace(query=urlencode(params)).geturl(), context=context, timeout=15) as response:
            rows, more = html_entries(response.read(), profile)
        if all(row["url"] in seen for row in rows):
            raise ValueError("Scholar 重复返回同一页，无法完整核对。")
        yield from rows
        if not more:
            return
        seen.update(row["url"] for row in rows)
        start += len(rows)


def main():
    parser = argparse.ArgumentParser(description="核对 Google Scholar 与网站论文标题")
    parser.add_argument("source", nargs="?", type=Path, help="离线使用时指定主页 HTML 或导出 CSV")
    args = parser.parse_args()
    try:
        profile = yaml.safe_load((ROOT / "_config.yml").read_text("utf-8"))["author"]["googlescholar"]
        papers = yaml.safe_load((ROOT / "_data/publications.yml").read_text("utf-8"))
        listed = {title_key(paper["title"]) for paper in papers}
        entries = {title_key(row["title"]): row for row in scholar_entries(profile, args.source)}
        if not entries:
            raise ValueError("未读取到论文，请检查输入文件。")
        missing = [row for key, row in entries.items() if key not in listed]
        report = {"source": str(args.source or profile), "publications": list(entries.values()), "missing": missing}
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (TimeoutError, URLError) as error:
        reason = "访问超时" if isinstance(getattr(error, "reason", error), TimeoutError) else str(error)
        parser.exit(1, f"无法读取 Google Scholar（{reason}），可改用离线 HTML 或 CSV。\n")
    except (OSError, ValueError, yaml.YAMLError, csv.Error, KeyError) as error:
        parser.exit(1, f"核对失败，{error}\n")

    print(f"共读取 {len(entries)} 个不同标题，网站待核对 {len(missing)} 项。")
    for row in missing:
        print(f"- {row['title']}\n  {row['url']}")
    print(f"已保存至 {OUTPUT}")


if __name__ == "__main__":
    main()
