"""Keys are matched by keyboard position, so a Korean input method does not break them."""
import unittest

import pygame

import marathon


class Keys(unittest.TestCase):
    def test_korean_b_is_still_the_b_key(self):
        # what the log showed with the Korean input method on: key=12640 (a hangul letter), scancode=5 (position of B)
        self.assertEqual(marathon.game_key(12640, pygame.KSCAN_B), pygame.K_b)

    def test_every_game_key_is_found_by_position_whatever_letter_it_sends(self):
        for scan, key in marathon.KEY_BY_SCANCODE.items():
            self.assertEqual(marathon.game_key(0x3131, scan), key)

    def test_keys_without_a_position_entry_keep_their_own_code(self):
        self.assertEqual(marathon.game_key(pygame.K_LEFT, pygame.KSCAN_LEFT), pygame.K_LEFT)

    def test_handle_key_toggles(self):
        class G:
            pass
        from types import SimpleNamespace as NS
        g = NS(viz=NS(show_all=False), feedback=NS(toggle_shake=lambda: None, shake_on=True), shake_on=True,
               blend=NS(toggle=lambda: None, set_option=lambda k: None), sound=NS(toggle_mute=lambda: None),
               start=lambda: None, reset=lambda: None)
        self.assertTrue(marathon.handle_key(g, marathon.game_key(12640, pygame.KSCAN_B)))
        self.assertTrue(g.viz.show_all)
        self.assertFalse(marathon.handle_key(g, pygame.K_x))


if __name__ == "__main__":
    unittest.main()
