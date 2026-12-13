import pandas as pd

from gmleads.cli import main


def test_demo_run(tmp_path, capsys):
    code = main(["--demo", "--config", "none.toml", "--out", str(tmp_path), "--name", "demo", "-q"])
    assert code == 0
    out = capsys.readouterr().out
    assert "Компаний в таблице" in out
    df = pd.read_excel(tmp_path / "demo.xlsx")
    assert len(df) > 300
    assert (tmp_path / "demo.csv").exists()


def test_bbox_and_filters(tmp_path):
    code = main(
        [
            "--demo",
            "--config",
            "none.toml",
            "--bbox",
            "49.97,36.20,50.02,36.28",
            "--min-rating",
            "4.7",
            "--no-csv",
            "--out",
            str(tmp_path),
            "--name",
            "c",
            "-q",
        ]
    )
    assert code == 0
    df = pd.read_excel(tmp_path / "c.xlsx")
    assert (df["Рейтинг"] >= 4.7).all()
    assert not (tmp_path / "c.csv").exists()


def test_needs_query(monkeypatch, capsys):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    assert main(["--config", "none.toml", "--city", "Харків"]) == 2


def test_no_key_is_error(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    assert main(["стоматологія", "--city", "Харків"]) == 1
    assert "GOOGLE_MAPS_API_KEY" in capsys.readouterr().err
