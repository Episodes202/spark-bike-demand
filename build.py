from pathlib import Path

Path("dashboard.html").write_text(
    Path("template.html")
    .read_text(encoding="utf8")
    .replace("__DATA__", Path("predictions.json").read_text()),
    encoding="utf8",
)
