"""Antchonk : où il est proposé, le réglage écrit, le profil d'usage, le passage d'un moteur à l'autre, le retrait. Aucun moteur n'est lancé."""
import shutil
import struct
import unittest
import zipfile
from array import array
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
    (rtx / "experts.profile").write_bytes(b"C2PR" + struct.pack("<2i", 29, 512) + array("f", [0.5] * (29 * 512)).tobytes())
    return rtx


def write_trace(path: Path, tokens: int, expert: int, cut: bytes = b"") -> None:
    """Ce que le moteur note quand chaque token prend dix fois le même expert, dans chaque couche."""
    with open(path, "wb") as f:
        for layer in range(antchonk.LAYERS):
            f.write(struct.pack("<3i", layer, tokens, 0) + struct.pack(f"<{10 * tokens}H", *[expert] * (10 * tokens)))
        f.write(cut)


def profile(path: Path) -> array:
    raw, values = path.read_bytes(), array("f")
    assert raw[:4] == b"C2PR" and struct.unpack_from("<2i", raw, 4) == (antchonk.LAYERS, antchonk.EXPERTS)
    values.frombytes(raw[12:])
    return values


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
        shutil.copyfile(antchonk.LEARNED, antchonk.PROFILE)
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
        self.assertEqual((config["env"]["NCX_FILE_RAM_GIB"], config["env"]["NCX_RAM_KEEP_GIB"]), ("1.5", "4.5"))
        roomy = antchonk.run_config("x", fake_engine(core.ANTCHONK / "engine"), core.ANTCHONK, Path("m"), {}, 4096, 22.6, PC._replace(ram=63.7))
        self.assertNotIn("NCX_FILE_RAM_GIB", roomy["env"])      # assez de mémoire : le moteur en décide mieux lui-même
        (row,) = core._antchonk_models()
        self.assertEqual((row["id"], row["ok"], row["context"], row["images"], row["quant"]), ("nemochonk-iq2_xxs", True, 131072, True, "IQ2_XXS"))
        self.assertEqual(core.short_title(row["id"]), "Mistral 5 Nano")
        self.assertEqual(catalog._installed_tags()["nemochonk-iq2_xxs"], row["id"])
        self.assertEqual(config["env"]["NCX_PROFILE"], str(antchonk.PROFILE))
        for gone in (core.ANTCHONK / "models" / antchonk.READER[0], antchonk.PROFILE):      # sans son profil, le moteur tournerait lentement sans rien dire
            gone.unlink()
            self.assertIn(gone.name, core._antchonk_models()[0]["problem"])
            gone.write_bytes(b"")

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

    def test_usage_profile(self):
        """Ce que le moteur a noté devient un profil à son format, mêlé au sien."""
        trace, out = HOME / "essai.trace", HOME / "essai.profile"
        engine = fake_engine(HOME / "profil") / "experts.profile"
        write_trace(trace, 3, 7, cut=b"fin perdue")
        count, tokens = antchonk.uses(trace)
        self.assertEqual((tokens, sum(count), count[7], count[8]), (3, 3 * 10 * antchonk.LAYERS, 30, 0))
        antchonk.write_profile(count, tokens, engine, out)
        values = profile(out)
        self.assertEqual(len(values), antchonk.LAYERS * antchonk.EXPERTS)
        self.assertAlmostEqual(values[7], 0.7 * 10 + 0.3 * 0.5, 4)
        self.assertAlmostEqual(values[8], 0.3 * 0.5, 4)
        for other in (b"un autre format", b"C2PR" + struct.pack("<2i", 29, 512) + b"trop court"):
            engine.write_bytes(other)
            with self.assertRaises(core.EloError):
                antchonk.write_profile(count, tokens, engine, out)

    def test_profile_and_questions_of_elobot(self):
        values = profile(antchonk.LEARNED)
        for layer in range(antchonk.LAYERS):          # dix experts par token dans chaque couche
            self.assertAlmostEqual(sum(values[layer * antchonk.EXPERTS:(layer + 1) * antchonk.EXPERTS]), 10, 2)
        self.assertGreater(len(antchonk.QUESTIONS.read_text(encoding="utf-8").splitlines()), 20)

    def test_learning(self):
        """`elobot tune NOM --base` : le profil d'EloBot est refait, et celui que le moteur lit le suit."""
        self.install("IQ2_XXS")
        (model,) = core._antchonk_models()
        asked, started, learned, questions = [], [], HOME / "appris.profile", HOME / "questions.txt"
        questions.write_text("a\n\nb\n", encoding="utf-8")
        with mock.patch.multiple(antchonk, LEARNED=learned, QUESTIONS=questions), \
                mock.patch.multiple(core, wait_ready=mock.DEFAULT, start_server=lambda m: started.append(core.read_json(Path(m["config"]))["env"]),
                                    stream_chat=lambda messages, **more: iter(asked.append((messages[0]["content"], more["effort"])) or
                                                                              write_trace(core.ANTCHONK / "apprend.trace", 1, 7) or ()),
                                    stop_server=mock.Mock(side_effect=lambda: write_trace(core.ANTCHONK / "apprend.trace", 1200, 7))):
            self.assertEqual(antchonk.learn(model), 1200)
            self.assertEqual((asked, started[0]["NCX_ROUTE_TRACE"]), ([("a", "none"), ("b", "high")], str(core.ANTCHONK / "apprend.trace")))
            self.assertEqual(list(core.ANTCHONK.glob("apprend.*")), [])
            self.assertAlmostEqual(profile(learned)[7], 0.7 * 10 + 0.3 * 0.5, 4)
            self.assertEqual(antchonk.PROFILE.read_bytes(), learned.read_bytes())
            core.stop_server.side_effect = lambda: write_trace(core.ANTCHONK / "apprend.trace", 10, 9)      # un moteur qui n'a presque rien noté
            with self.assertRaises(core.EloError):
                antchonk.learn(model)
            self.assertAlmostEqual(profile(learned)[9], 0.3 * 0.5, 4)
            with mock.patch.object(core, "stream_chat", lambda messages, **more: iter(asked.append(messages[0]["content"]) or ())), \
                    self.assertRaises(core.EloError):
                antchonk.learn(model)                 # un moteur qui ne note rien : inutile de poser toutes les questions
            self.assertEqual([x for x in asked if isinstance(x, str)], ["a"])

    def test_other_programs_make_room_only_when_memory_runs_short(self):
        """Si le modèle répond et que la mémoire libre approche du seuil du moteur, et pas plus d'une fois en cinq minutes."""
        class Done(Exception):
            pass
        for loaded, free, waits in ((True, antchonk.LOW - 1, [1, 300, 1, 300]), (True, antchonk.LOW + 1, [1] * 4), (False, 0, [1] * 4)):
            with mock.patch.object(antchonk, "others_rest") as rest, mock.patch("psutil.virtual_memory", return_value=mock.Mock(available=free)), \
                    mock.patch.object(antchonk.time, "sleep", side_effect=[None] * 4 + [Done]) as wait, mock.patch("builtins.print"):
                with self.assertRaises(Done):
                    antchonk.keep_room(lambda: loaded)      # noqa: B023
            self.assertEqual(([c.args[0] for c in wait.call_args_list][:4], rest.call_count), (waits, waits.count(300)), (loaded, free))

    def test_only_other_programs_rest(self):
        """Ni EloBot, ni ce qu'il a lancé (le moteur), ni ce qui l'a lancé, ni le programme dont la fenêtre est devant."""
        me, app, tab, tool = mock.Mock(pid=10), mock.Mock(pid=30), mock.Mock(pid=31), mock.Mock(pid=32)
        me.parents.return_value, me.children.return_value = [mock.Mock(pid=1)], [mock.Mock(pid=11)]
        app.name.return_value, app.parent.return_value, app.children.return_value = "navigateur", mock.Mock(**{"name.return_value": "explorer"}), [tab, tool]
        tab.name.return_value, tab.parent.return_value = "navigateur", app      # la fenêtre appartient à un programme lancé par un autre du même nom
        tool.name.return_value = "autre"              # lancé depuis lui, mais un autre programme : le bureau de Windows a lancé presque tout
        with mock.patch("ctypes.windll", create=True) as windows, mock.patch("psutil.Process", side_effect=lambda pid=None: {None: me, 31: tab}[pid]), \
                mock.patch("psutil.pids", return_value=[1, 10, 11, 20, 21, 30, 31, 32]):
            windows.user32.GetForegroundWindow.return_value = 77
            windows.user32.GetWindowThreadProcessId.side_effect = lambda _window, pid: setattr(pid._obj, "value", 31)
            windows.kernel32.OpenProcess.side_effect = lambda _rights, _inherit, pid: {20: 500, 32: 501}.get(pid)      # 21 : Windows le refuse
            antchonk.others_rest()
        self.assertEqual([c.args[2] for c in windows.kernel32.OpenProcess.call_args_list], [20, 21, 32])
        self.assertEqual((windows.psapi.EmptyWorkingSet.call_count, windows.kernel32.CloseHandle.call_count), (2, 2))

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
        with mock.patch.object(core, "health", return_value=None), mock.patch.object(core, "default_model", return_value={"id": "x", "engine": "antchonk"}), \
                mock.patch("builtins.input", return_value="non"), mock.patch.object(antchonk, "learn") as learn:
            with self.assertRaises(core.EloError):    # rien à chercher pour ce moteur
                __main__.cmd_tune([])
            self.assertEqual(__main__.cmd_tune(["--base"]), 1)
            learn.assert_not_called()
        running = {"id": "x", "loaded": True}         # l'apprentissage échoue : le modèle qui tournait revient quand même
        with mock.patch.object(core, "health", return_value=running), mock.patch.object(core, "find_model", return_value={"id": "x", "engine": "antchonk"}), \
                mock.patch("builtins.input", return_value="o"), mock.patch.object(antchonk, "learn", side_effect=core.EloError("panne")), \
                mock.patch.object(core, "stop_server") as stop, mock.patch.object(__main__, "cmd_start") as start:
            with self.assertRaises(core.EloError):
                __main__.cmd_tune(["--base"])
            self.assertEqual((stop.call_count, start.call_args.args[0]), (1, ["x"]))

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
        raw = (core.antchonk_root().parent / "rtx" / "experts.profile").read_bytes()      # le profil auquel write_profile mêle le nôtre
        self.assertEqual((raw[:4], struct.unpack_from("<2i", raw, 4)[1], len(raw) >= 12 + 4 * antchonk.LAYERS * antchonk.EXPERTS), (b"C2PR", antchonk.EXPERTS, True))


if __name__ == "__main__":
    unittest.main()
