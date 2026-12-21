import unittest
from unittest.mock import Mock, patch

from src import child_login as child


class TestChildLogin(unittest.TestCase):
    def run_frames(self, frames, fresh=True, switch=False):
        executor = Mock(trigger_tasks=[])
        manager = Mock()
        self.click = Mock(return_value=True)
        clock = [0]

        def frame(**kwargs):
            if switch:
                manager.uses_child_session.return_value = False
            return frames.pop(0) if frames else None

        executor.method.get_frame.side_effect = frame
        with (patch.object(child, 'RewardsReader') as reader,
              patch.object(child, 'normalize_frame', side_effect=lambda f: f),
              patch.object(child, 'gray', side_effect=lambda f: f),
              patch.object(child.login, '_can_click', return_value=True),
              patch.object(child.login, '_click_login', self.click),
              patch.object(child.login, '_find_login', side_effect=lambda _, f, t: 1 if f[0]=='title' else None)):
            reader.return_value.world.side_effect = lambda f: f[0] == 'world'
            reader.return_value.is_menu.side_effect = lambda f: f[0] == 'menu'
            return child.confirm_login(executor, None, manager, fresh=fresh, timeout=10,
                                       clock=lambda: clock[0], sleep=lambda _: clock.__setitem__(0, clock[0]+1))

    def test_title_and_transition(self):
        self.assertIsNone(self.run_frames([['title'], ['load'], ['world'], ['menu'], ['menu']], False))
        self.click.assert_called_once()

    def test_stale_or_nonconsecutive(self):
        frame = ['world']
        self.assertIn('超时', self.run_frames([frame, frame, None, ['world']]))

    def test_retry_bound(self):
        self.assertIn('超时', self.run_frames([['title'] for _ in range(10)]))
        self.assertEqual(2, self.click.call_count)

    def test_switch_and_missing(self):
        self.assertIn('切换', self.run_frames([['title']], switch=True))
        self.click.assert_not_called()
        self.assertIn('没有有效画面', self.run_frames([]))

    def test_existing_game(self):
        self.assertIsNone(self.run_frames([['coffee']], False))
        self.click.assert_not_called()
