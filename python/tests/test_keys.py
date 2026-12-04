"""Keys are matched by keyboard position, so a Korean input method does not break them.
Space starts / pauses / resumes, A S D Z X C switch things, and the switched-on ones show at the bottom."""
import unittest
from types import SimpleNamespace as NS

import pygame

import marathon
from world import World


def fake_game(status=World.RUN):
    log = []
    g = NS(viz=NS(show_all=False), feedback=NS(toggle_shake=lambda: log.append("shake"), shake_on=True), shake_on=True,
           blend=NS(toggle=lambda: log.append("blend"), set_option=lambda k: log.append(("option", k)), visible=False),
           sound=NS(toggle_mute=lambda: log.append("mute"), muted=False), show_track=True, paused=False,
           world=NS(status=status), start=lambda: log.append("start"), reset=lambda: log.append("reset"),
           space=lambda: log.append("space"))
    return g, log


class Keys(unittest.TestCase):
    def test_korean_a_is_still_the_a_key(self):
        # with the Korean input method on, A sends the letter 'ㅁ' (12609) but the scancode of the A position
        self.assertEqual(marathon.game_key(12609, pygame.KSCAN_A), pygame.K_a)

    def test_every_game_key_is_found_by_position_whatever_letter_it_sends(self):
        for scan, key in marathon.KEY_BY_SCANCODE.items():
            self.assertEqual(marathon.game_key(0x3131, scan), key)

    def test_keys_without_a_position_entry_keep_their_own_code(self):
        self.assertEqual(marathon.game_key(pygame.K_LEFT, pygame.KSCAN_LEFT), pygame.K_LEFT)

    def test_the_new_keys(self):
        g, log = fake_game()
        for key in (pygame.K_SPACE, pygame.K_c, pygame.K_s, pygame.K_d, pygame.K_z, pygame.K_x, pygame.K_0, pygame.K_3):
            self.assertTrue(marathon.handle_key(g, key))
        self.assertEqual(log, ["space", "reset", "shake", "mute", "blend", ("option", 0), ("option", 3)])
        self.assertTrue(g.show_track is False)                     # Z switched the route off
        self.assertTrue(marathon.handle_key(g, pygame.K_a))
        self.assertTrue(g.viz.show_all)

    def test_the_old_keys_do_nothing_any_more(self):
        g, log = fake_game()
        for key in (pygame.K_b, pygame.K_m, pygame.K_p, pygame.K_n, pygame.K_r):
            self.assertFalse(marathon.handle_key(g, key))
        self.assertEqual(log, [])
        self.assertFalse(g.viz.show_all)


class Chips(unittest.TestCase):
    def test_switched_on_keys_are_marked(self):
        g, _ = fake_game()
        on = {k: v for k, _, v in marathon.key_chips(g)}
        self.assertEqual(on, {"Space": False, "A": False, "S": True, "D": False, "Z": True, "X": False, "C": False})
        g.viz.show_all, g.sound.muted, g.blend.visible, g.paused, g.feedback.shake_on = True, True, True, True, False
        on = {k: v for k, _, v in marathon.key_chips(g)}
        self.assertEqual(on, {"Space": True, "A": True, "S": False, "D": True, "Z": True, "X": True, "C": False})

    def test_space_label_follows_the_state(self):
        label = lambda g: dict((k, l) for k, l, _ in marathon.key_chips(g))["Space"]
        g, _ = fake_game(World.READY)
        self.assertEqual(label(g), "시작")
        g, _ = fake_game(World.RUN)
        self.assertEqual(label(g), "일시정지")
        g.paused = True
        self.assertEqual(label(g), "계속")
        g, _ = fake_game(World.FINISHED)
        self.assertEqual(label(g), "다시 시작")


class SpaceLogic(unittest.TestCase):
    """Game.space() on a bare object (no window): start, pause, resume, restart."""

    def make(self, status):
        calls = []
        game = marathon.Game.__new__(marathon.Game)
        game.world = NS(status=status)
        game.paused = False
        game.sound = NS(pause=lambda p: calls.append(("pause", p)), play=lambda *a, **k: calls.append(("play", a[0])))
        game.start = lambda: calls.append("start")
        return game, calls

    def test_space_starts_when_ready_and_restarts_after_the_end(self):
        for status in (World.READY, World.FINISHED, World.OVER):
            game, calls = self.make(status)
            game.space()
            self.assertEqual(calls, ["start"], status)
            self.assertFalse(game.paused)

    def test_space_pauses_and_resumes_while_running(self):
        game, calls = self.make(World.RUN)
        game.space()
        self.assertTrue(game.paused)
        game.space()
        self.assertFalse(game.paused)
        self.assertEqual(calls, [("pause", True), ("pause", False), ("play", "select")])

    def test_update_does_nothing_while_paused(self):
        game, _ = self.make(World.RUN)
        game.paused = True
        game.runner = None                                       # any use of the world or runner would fail
        self.assertIsNone(marathon.Game.update(game, 1 / 60, None))


if __name__ == "__main__":
    unittest.main()
