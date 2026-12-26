import ast, unittest
from pathlib import Path

class SchedulerGuards(unittest.TestCase):
 def test_no_deploy_actions(self):
  source=Path(__file__).with_name('scheduled_runner.py').read_text(encoding='utf-8')
  tree=ast.parse(source)
  self.assertNotIn('publish(',source)
  self.assertNotIn('rollback(',source)
  self.assertIn('LK_NBLCK',source)
  self.assertIn('timeout=180',source)
  self.assertIn('can_publish',source)
 def test_one_shot(self):
  source=Path(__file__).with_name('scheduled_runner.py').read_text(encoding='utf-8')
  self.assertIn('"--once"',source)
  self.assertIn('stdout=subprocess.DEVNULL',source)
  self.assertIn('stderr=subprocess.DEVNULL',source)
if __name__=='__main__':unittest.main()
