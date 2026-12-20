# 核对论文列表

在仓库根目录运行以下命令。首次使用时先安装脚本依赖。

```sh
python3 -m pip install PyYAML beautifulsoup4 certifi
python3 google_scholar_crawler/check_publications.py
```

脚本读取 `_config.yml` 中的 Google Scholar 主页。若访问超时或遇到验证码，可在浏览器中展开全部论文并保存网页，或选中全部论文导出 CSV。任选一个文件离线核对。

```sh
python3 google_scholar_crawler/check_publications.py profile.html
python3 google_scholar_crawler/check_publications.py citations.csv
```

脚本对照 `_data/publications.yml` 的标题，忽略大小写、空格及标点差异。终端列出待补标题和 Scholar 链接，CSV 模式提供标题检索链接。脚本保留来源中可见的标题、作者、发表渠道和年份。结果保存在已被 Git 忽略的 `google_scholar_crawler/results/publications.json`。请人工核实改名、发表版本和共一署名，脚本不会修改网站或原有引用统计流程。
