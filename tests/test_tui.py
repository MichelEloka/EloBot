"""L'interface de terminal, ouverte sans écran : ses pages, son menu, et le robot qui suit la souris."""
import unittest

from textual.widgets import ContentSwitcher

from elobot import mascot, tui


class Terminal(unittest.IsolatedAsyncioTestCase):
    async def test_pages_and_menu(self):
        app = tui.EloApp(autostart=False)
        async with app.run_test(size=(120, 36)) as pilot:
            for key, page in (("f2", "modeles"), ("f3", "moniteur"), ("f4", "harness"), ("f1", "discuter")):
                await pilot.press(key)
                await pilot.pause()
                self.assertEqual(app.query_one("#pages", ContentSwitcher).current, page)
            await pilot.press("ctrl+k")
            await pilot.pause()
            self.assertIsInstance(app.screen, tui.Menu)
            await pilot.press("escape")
            await pilot.pause()
            self.assertNotIsInstance(app.screen, tui.Menu)

    def test_robot_follows_the_mouse(self):
        now = [100.0]
        robot = mascot.Mascot(clock=lambda: now[0])
        seen = {}
        for side, x in (("gauche", -60), ("droite", 60)):
            robot.point(x, 0)
            for _ in range(40):
                now[0] += .05
                robot.step()
            seen[side] = "\n".join("".join(c for c, _ in row) for row in robot.frame())
        self.assertNotEqual(seen["gauche"], seen["droite"])


if __name__ == "__main__":
    unittest.main()
