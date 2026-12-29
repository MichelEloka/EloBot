"""Antchonk : où il est proposé, le réglage écrit, le passage d'un moteur à l'autre, le retrait. Aucun moteur n'est lancé."""
import shutil
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tests import HOME
from elobot import __main__, antchonk, catalog, checks, core

CARD = {"index": 0, "name": "NVIDIA GeForce RTX 5070 Laptop GPU", "total": 8151.0, "cap": 12.0, "screen": False}
PC = antchonk.PC(8.0, 31.5, 0, False)


def fake_engine(home: Path) -> Path:
    """Un dossier d'Antchonk vide, avec les réglages livrés par son auteur. Rend son dossier `rtx`."""
    rtx = home / "rtx"
    (rtx / "engine").mkdir(parents=True, exist_ok=True)
    (rtx / "engine" / "antchonk.exe").write_bytes(b"")
    core.write_json(rtx / "config.json", {"max_tokens": 64000, "server": {"model_name": "x", "mtp": True}, "engine_env": {"NCX_RAM_KEEP_GIB": "4.5"},
                                          "engine_args": ["--kv", "bf16", "--tmax", "64", "--vram-reserve-mib", "1024"]})
    return rtx


class Antchonk(unittest.TestCase):
    def tearDown(self):
        shutil.rmtree(core.ANTCHONK, ignore_errors=True)

    def install(self, quant: str, images: bool = True) -> dict:
        """Ce qu'une installation laisse sur le disque, avec des fichiers vides."""
        rtx, models = fake_engine(core.ANTCHONK / "engine"), core.ANTCHONK / "models"
        models.mkdir(exist_ok=True)
        for folder in ("cuda", "tokenizer"):
            (core.ANTCHONK / folder).mkdir(exist_ok=True)
        model, reader = models / antchonk.NAME.format(quant), models / antchonk.READER[0]
        model.write_bytes(b"gguf")
        reader.write_bytes(b"images")
        name = f"nemochonk-{quant.lower()}"
        config = antchonk.run_config(name, rtx, core.ANTCHONK / "cuda", model, {"--vision": str(reader), "--vision-mode": "demand"} if images else {},
                                     131072, 22.6, PC)
        core.write_json(core.ANTCHONK / f"{name}.json", config)
        core.write_json(core.ANTCHONK / f"{name}.shared-settings.json", {"temperature": 1})      # écrit par le serveur
        return config

    def test_only_on_cards_that_can_run_it(self):
        for card, expected in ((CARD, core.WIN), ({**CARD, "total": 6144.0}, False), ({**CARD, "cap": 7.5}, False), ({**CARD, "cap": None}, False), (None, False)):
            with mock.patch.object(checks, "gpu", return_value=card):
                self.assertEqual(antchonk.family() is not None, expected, card)

    @unittest.skipUnless(core.WIN, "Antchonk n'existe que sous Windows")
    def test_folder_the_engine_cannot_read(self):
        antchonk.check_folder()
        with mock.patch.object(antchonk, "ANTCHONK", Path("C:/данные/数据")), self.assertRaises(core.EloError):
            antchonk.check_folder()

    def test_size_for_this_pc(self):
        for pc, fits, choice in ((PC, ["slow", "slow", "tight", "ok"], "IQ2_XXS"), (PC._replace(card=12.0, ram=63.7), ["ok"] * 4, "IQ3_S"),
                                 (PC._replace(ram=15.7), ["slow"] * 4, "IQ2_XXS")):
            with mock.patch.object(antchonk, "this_pc", return_value=pc):
                f = antchonk.family()
            self.assertEqual([z["fit"] for z in f["sizes"]], fits, pc)
            self.assertEqual(catalog.pick_size(f)["model"], choice, pc)

    def test_catalog(self):
        """Une seule fois Mistral 5 Nano, sauf pour qui l'a déjà dans Strata : il doit pouvoir y changer ses réglages."""
        def row(family, title, engine, **size):
            return {"family": family, "title": title, "engine": engine, "sizes": [{"model": "IQ2_XXS", "fit": "ok", "installed": None, **size}]}
        poly, alone = row("nemochonk", "Linux", "poly", fit="linux"), row("nemochonk", "Mistral 5 Nano", "antchonk")
        for ours, tags, expected in ((alone, {}, ["Mistral 5 Nano"]), (None, {}, ["Mistral"]),
                                     (alone, {"nemochonk-iq2_xxs@strata": "x@strata"}, ["Mistral (Strata)", "Mistral 5 Nano"])):
            merged = catalog._merge({"families": [poly], "pc": {}}, {"families": [row("strata/nemochonk", "Mistral", "strata-app")]}, ours)
            core.write_json(catalog.CACHE, {**merged, "built": catalog.time.time(), "version": catalog.__version__})
            self.addCleanup(catalog.CACHE.unlink, missing_ok=True)
            with mock.patch.object(catalog, "_installed_tags", return_value=tags):
                self.assertEqual([f["title"] for f in catalog.catalog()["families"]], expected)

    def test_installed_model(self):
        config = self.install("IQ2_XXS")
        self.assertIn("demand", config["user_args"])
        self.assertEqual(config["user_args"][-4:], ["--ram-gib", "-1", "--vram-gib", "0"])
        self.assertEqual(config["user_args"][config["user_args"].index("--vram-reserve-mib") + 1], "512")
        (row,) = core._antchonk_models()
        self.assertEqual((row["id"], row["ok"], row["context"], row["images"], row["quant"]), ("nemochonk-iq2_xxs", True, 131072, True, "IQ2_XXS"))
        self.assertEqual(core.short_title(row["id"]), "Mistral 5 Nano")
        self.assertEqual(catalog._installed_tags()["nemochonk-iq2_xxs"], row["id"])
        (core.ANTCHONK / "models" / antchonk.READER[0]).unlink()
        self.assertIn(antchonk.READER[0], core._antchonk_models()[0]["problem"])

    def test_removal(self):
        self.install("IQ2_XXS")
        self.install("IQ2_S")
        first, last = core._antchonk_models()
        antchonk.removal(first, False)
        self.assertEqual(len(core._antchonk_models()), 2)
        self.assertEqual(antchonk.removal(first, True)["failed"], [])
        self.assertEqual(core._antchonk_models(), [last])
        self.assertTrue(last["ok"])
        self.assertEqual(antchonk.removal(last, True)["failed"], [])
        self.assertFalse(core.ANTCHONK.exists())

    def test_files_of_strata_are_shared_not_trusted(self):
        """Un fichier que Strata a déjà n'est pas retéléchargé ; abîmé, il est laissé à Strata et le nôtre se télécharge."""
        name = antchonk.NAME.format("IQ2_XXS")
        theirs, ours = HOME / "strata" / name, core.ANTCHONK / "models" / name
        theirs.parent.mkdir(exist_ok=True)
        theirs.write_bytes(b"gguf")
        core.write_json(HOME / "strata.json", {"args": ["--model", str(theirs)]})
        core.DATA.mkdir(exist_ok=True)
        with mock.patch.object(core, "_strata_models", return_value=[{"config": str(HOME / "strata.json")}]):
            self.assertAlmostEqual(antchonk.download_gb("IQ2_XXS"), antchonk.READER[1] / 1e9)
            for good in (False, True):
                setup = mock.Mock()
                setup.sha256_matches.return_value = good
                antchonk._model_file(setup, antchonk.GGUF, name, 4, "x", "Modèle")
                self.assertEqual(ours.exists(), good)
                self.assertEqual(theirs.read_bytes(), b"gguf")
        self.assertTrue(ours.samefile(theirs))

    def test_engine_is_replaced_only_when_ours_and_old(self):
        archive = HOME / "moteur.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("antchonk-9/rtx/engine/antchonk.exe", "neuf")
        setup = mock.Mock()
        setup.atomic.replace = lambda a, b: a.replace(b)
        ours = core.ANTCHONK / "engine"
        with mock.patch.object(core, "APP", HOME / "nulle" / "part"), mock.patch.dict("os.environ"), mock.patch.object(antchonk, "_fetch", return_value=archive) as fetch:
            core.os.environ.pop("ELOBOT_ANTCHONK", None)
            fake_engine(ours)                         # une ancienne version, posée par EloBot
            for downloads in (1, 1):                  # remplacée une fois, puis gardée
                self.assertEqual(antchonk._engine(setup), ours / "rtx")
                self.assertEqual((ours / "rtx/engine/antchonk.exe").read_text(), "neuf")
                self.assertEqual(fetch.call_count, downloads)
            self.assertEqual([p.name for p in core.ANTCHONK.iterdir()], ["engine"])
            core.os.environ["ELOBOT_ANTCHONK"] = str(HOME / "le sien")
            fake_engine(HOME / "le sien")
            self.assertEqual(antchonk._engine(setup), HOME / "le sien" / "rtx")
            self.assertEqual(fetch.call_count, 1)

    def test_engine_folder(self):
        with mock.patch.object(core, "APP", HOME / "nulle" / "part"), mock.patch.dict("os.environ"):
            core.os.environ.pop("ELOBOT_ANTCHONK", None)
            with self.assertRaises(core.EloError):
                core.root("antchonk")
            fake_engine(HOME / "le mien")
            core.os.environ["ELOBOT_ANTCHONK"] = str(HOME / "le mien")
            self.assertEqual(core.root("antchonk"), HOME / "le mien" / "terminal")

    def test_only_polystrata_changes_model_without_a_restart(self):
        for now in ("poly", "antchonk", "strata"):
            for then in ("poly", "antchonk", "strata"):
                with mock.patch.multiple(core, health=lambda: {"engine": now}, stop_server=mock.DEFAULT, start_server=mock.DEFAULT, wait_ready=mock.DEFAULT,    # noqa: B023
                                         call=mock.Mock(return_value=(200, {})), save_settings=mock.DEFAULT) as m:
                    core.switch({"id": "x", "engine": then})
                self.assertEqual(m["stop_server"].called, (now, then) != ("poly", "poly"), (now, then))

    def test_commands(self):
        self.assertEqual(catalog._command({"engine": "antchonk"}, "travail.json")[-2:], [antchonk.__file__, "travail.json"])
        self.assertIn("--family", catalog._command({"engine": "poly", "family": "gemma4", "model": "Q4", "images": False}, ""))
        self.assertIn("--custom-gguf", catalog._command({"engine": "own", "path": "a.gguf", "images": False}, ""))
        with mock.patch.object(core, "health", return_value=None), mock.patch.object(core, "default_model", return_value={"id": "x", "engine": "antchonk"}):
            with self.assertRaises(core.EloError):
                __main__.cmd_tune([])

    def test_same_files_as_the_engine(self):
        try:
            theirs = core.read_json(core.antchonk_root().parent / "rtx" / "models.json")
        except core.EloError:
            self.skipTest("Antchonk n'est pas sur ce PC")
        models = {m["id"]: m for m in theirs["models"]}
        for quant, ours in antchonk.SIZES.items():
            m = models[quant]
            self.assertEqual((m["file"], (m["bytes"], m["sha256"], m["experts_gib"])), (antchonk.NAME.format(quant), ours))
        for name, ours in (("pictures", antchonk.READER), ("drafter", antchonk.DRAFTER)):
            self.assertEqual((theirs[name]["file"], theirs[name]["bytes"], theirs[name]["sha256"]), ours)


if __name__ == "__main__":
    unittest.main()
