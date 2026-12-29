"""Le serveur : ce qu'il fait quand la carte graphique a perdu le modèle pendant une veille du PC."""
import unittest
from unittest import mock

import tests  # noqa: F401 - ses vraies données ne sont jamais touchées
from elobot import serve


class Awake(Exception):
    """Arrête la surveillance, qui ne finit jamais d'elle-même."""


class Sleep(unittest.TestCase):
    def watch(self, *clock) -> int:
        """Le nombre de déchargements quand l'horloge donne ces heures-là."""
        svc = mock.Mock()
        with mock.patch.object(serve.time, "time", side_effect=clock), mock.patch.object(serve.time, "sleep", side_effect=[None] * (len(clock) - 1) + [Awake]), \
                mock.patch("builtins.print"), self.assertRaises(Awake):
            serve._watch_sleep(svc)
        return svc.unload.call_count

    def test_unloads_after_a_long_sleep(self):
        self.assertEqual(self.watch(0, 5, 10, 15), 0)
        self.assertEqual(self.watch(0, 5, 5 + serve.NAP + 1, 10 + serve.NAP + 1), 1)

    def test_a_lost_card_restarts_the_engine(self):
        for line in ("ERR cudaMemGetInfo: out of memory", "ERR zeroing VRAM: out of memory"):
            engine = serve.server.StrataEngine.__new__(serve.server.StrataEngine)
            engine.ended = False
            with self.assertRaises(serve.server.EngineDied) as e:
                serve.raise_if_fatal_gpu(engine, line)
            self.assertTrue(engine.ended)              # la demande suivante le relance
            self.assertIn("Renvoie ta question", str(e.exception))

    def test_other_errors_do_not(self):
        engine = serve.server.StrataEngine.__new__(serve.server.StrataEngine)
        engine.ended = False
        serve.raise_if_fatal_gpu(engine, "ERR the prompt is longer than the context")
        self.assertFalse(engine.ended)


if __name__ == "__main__":
    unittest.main()
