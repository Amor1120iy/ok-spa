import textwrap
import unittest


class TestTrainingGoalPanel(unittest.TestCase):
    def _run_script(self, script):
        import subprocess
        import sys
        from pathlib import Path

        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(script)],
            cwd=str(Path(__file__).resolve().parent.parent),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + "\n" + result.stderr)
        return result.stdout

    def test_panel_commits_goal_keys_and_previews_the_plan(self):
        script = r'''
            import os
            os.environ['QT_QPA_PLATFORM'] = 'offscreen'
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([])
            from ok import og
            from ok.ui.qt.common.config import Language, cfg
            cfg.language = Language.CHINESE_SIMPLIFIED
            og.app = type('A', (), {'tr': staticmethod(lambda text: text)})()
            from src.daily_training_panel import DailyTrainingOptions
            from src import training_goals

            class Config(dict):
                def __init__(self, values):
                    super().__init__(values)
                    self.defaults = dict(values)

            values = {
                'Training Dungeon Category': '暂未选择',
                'Training Mode': 'Until Stamina Runs Out',
                'Training Runs': 1,
                'Training Claim Multiplier': 'auto',
                'Training Reserved Stamina': 0,
                'Training Combat Timeout (s)': 180.0,
                training_goals.TRAINING_GOAL_MODE: False,
                training_goals.TRAINING_GOALS: '',
                training_goals.TRAINING_INVENTORY: '',
                training_goals.TRAINING_WEEKLY_REMAINING: '',
            }
            config = Config(values)
            panel = DailyTrainingOptions(config)
            panel.set_editing_enabled(True)
            assert panel.goals_input.isHidden()
            assert panel._goal_summary_text(config)

            panel.goal_checkbox.setChecked(True)
            assert config[training_goals.TRAINING_GOAL_MODE] is True
            assert not panel.goals_input.isHidden()
            panel.goals_input.setPlainText('精炼石=20')
            assert config[training_goals.TRAINING_GOALS] == '精炼石=20'
            panel.inventory_input.setPlainText('精炼石=5')
            assert config[training_goals.TRAINING_INVENTORY] == '精炼石=5'
            panel.weekly_input.setText('1')
            panel._on_weekly_changed('1')
            assert config[training_goals.TRAINING_WEEKLY_REMAINING] == '1'

            summary = panel._goal_summary_text(config)
            assert '精炼石' in summary
            assert '5/20' in summary and '缺 15' in summary

            panel.goal_checkbox.setChecked(False)
            assert config[training_goals.TRAINING_GOAL_MODE] is False
            print('GOAL_PANEL_OK')
            '''
        out = self._run_script(script)
        self.assertIn("GOAL_PANEL_OK", out)

    def test_weekly_input_rejects_non_numbers(self):
        script = r'''
            import os
            os.environ['QT_QPA_PLATFORM'] = 'offscreen'
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([])
            from ok.ui.qt.common.config import Language, cfg
            cfg.language = Language.CHINESE_SIMPLIFIED
            from src.daily_training_panel import DailyTrainingOptions
            from src import training_goals

            class Config(dict):
                def __init__(self, values):
                    super().__init__(values)
                    self.defaults = dict(values)

            config = Config({
                training_goals.TRAINING_GOAL_MODE: True,
                training_goals.TRAINING_GOALS: '精炼石=20',
                training_goals.TRAINING_INVENTORY: '精炼石=5',
                training_goals.TRAINING_WEEKLY_REMAINING: 1,
            })
            panel = DailyTrainingOptions(config)
            panel.set_editing_enabled(True)
            panel.weekly_input.setText('abc')
            panel._on_weekly_changed('abc')
            assert config[training_goals.TRAINING_WEEKLY_REMAINING] == ''
            assert panel.weekly_input.text() == ''
            panel._on_weekly_changed('9')
            assert panel.weekly_input.text() == ''
            panel.weekly_input.setText('2')
            panel._on_weekly_changed('2')
            assert config[training_goals.TRAINING_WEEKLY_REMAINING] == '2'
            print('WEEKLY_INPUT_OK')
            '''
        out = self._run_script(script)
        self.assertIn("WEEKLY_INPUT_OK", out)


if __name__ == "__main__":
    unittest.main()
