"""Exercise launcher prompts and process isolation without starting a server."""
from contextlib import redirect_stderr
import getpass
import io
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import start_companion as launcher


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.env_patch = patch.dict(os.environ, {'EXAMPLE_INHERITED': 'keep-me'}, clear=True)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.run_patch = patch.object(launcher.subprocess, 'run', return_value=SimpleNamespace(returncode=0))
        self.run = self.run_patch.start()
        self.addCleanup(self.run_patch.stop)

    def test_preview_needs_no_prompts_and_uses_current_python(self):
        with patch('builtins.input', side_effect=AssertionError('no prompt')), \
                patch.object(launcher.getpass, 'getpass', side_effect=AssertionError('no secret prompt')):
            self.assertEqual(launcher.main([]), 0)
        command = self.run.call_args.args[0]
        self.assertEqual(command[0], sys.executable)
        self.assertEqual(Path(command[1]).name, 'serve_companion.py')
        self.assertEqual(command[2:], ['--provider', 'preview', '--port', '0', '--open'])
        self.assertIsNot(self.run.call_args.kwargs['env'], os.environ)
        self.assertEqual(self.run.call_args.kwargs['env'], dict(os.environ))

    def test_provider_key_names_and_child_environment_isolation(self):
        for provider, key_name, model_name in [
            ('doubao', 'ARK_API_KEY', 'ARK_MODEL'),
            ('gemini', 'GEMINI_API_KEY', 'GEMINI_MODEL'),
            ('grok', 'XAI_API_KEY', 'XAI_MODEL'),
        ]:
            with self.subTest(provider=provider), patch('builtins.input', return_value='example-model') as prompt, \
                    patch.object(launcher.getpass, 'getpass', return_value='secret-never-display') as secret:
                before = dict(os.environ)
                self.assertEqual(launcher.main(['--provider', provider]), 0)
                child_environment = self.run.call_args.kwargs['env']
                self.assertEqual(child_environment[key_name], 'secret-never-display')
                self.assertEqual(child_environment[model_name], 'example-model')
                self.assertEqual(child_environment['EXAMPLE_INHERITED'], 'keep-me')
                self.assertEqual(dict(os.environ), before)
                self.assertIn(model_name, prompt.call_args.args[0])
                self.assertIn(key_name, secret.call_args.args[0])
                self.assertNotIn('secret-never-display', repr(self.run.call_args.args))

    def test_existing_configuration_is_inherited_without_prompt(self):
        os.environ.update({'GEMINI_API_KEY': 'existing-secret', 'GEMINI_MODEL': 'existing-model'})
        before = dict(os.environ)
        with patch('builtins.input', side_effect=AssertionError('no prompt')), \
                patch.object(launcher.getpass, 'getpass', side_effect=AssertionError('no secret prompt')):
            self.assertEqual(launcher.main(['--provider', 'gemini', '--no-browser', '--port', '8123']), 0)
        self.assertEqual(self.run.call_args.args[0][2:], ['--provider', 'gemini', '--port', '8123'])
        self.assertEqual(self.run.call_args.kwargs['env'], before)
        self.assertEqual(dict(os.environ), before)

    def test_check_inherits_only_and_never_prompts_or_opens_browser(self):
        self.run.return_value = SimpleNamespace(returncode=1)
        with patch('builtins.input', side_effect=AssertionError('no prompt')), \
                patch.object(launcher.getpass, 'getpass', side_effect=AssertionError('no secret prompt')):
            self.assertEqual(launcher.main(['--provider', 'grok', '--check', '--open']), 1)
        self.assertEqual(self.run.call_args.kwargs['env'], dict(os.environ))
        self.assertEqual(self.run.call_args.args[0][2:], ['--provider', 'grok', '--port', '0', '--check'])

    def test_explicit_open_compatibility(self):
        self.assertEqual(launcher.main(['--open']), 0)
        self.assertIn('--open', self.run.call_args.args[0])

    def test_getpass_echo_fallback_is_refused_before_reading_secret(self):
        def fallback(prompt):
            warnings.warn('Would echo secret input', getpass.GetPassWarning)
            self.fail('The echoed-input fallback must never run')
        with patch('builtins.input', return_value='example-model'), \
                patch.object(launcher.getpass, 'getpass', side_effect=fallback), \
                redirect_stderr(io.StringIO()) as output:
            self.assertEqual(launcher.main(['--provider', 'doubao']), 1)
        self.run.assert_not_called()
        self.assertIn('无法隐藏密钥输入', output.getvalue())
        self.assertIn('ARK_API_KEY', output.getvalue())
        self.assertNotIn('ARK_MODEL', os.environ)

    def test_keyboard_interrupt_is_clean_and_does_not_spawn_child(self):
        with patch('builtins.input', return_value='example-model'), \
                patch.object(launcher.getpass, 'getpass', side_effect=KeyboardInterrupt), \
                redirect_stderr(io.StringIO()) as output:
            self.assertEqual(launcher.main(['--provider', 'grok']), 130)
        self.run.assert_not_called()
        self.assertNotIn('Traceback', output.getvalue())
        self.assertNotIn('XAI_MODEL', os.environ)

    def test_eof_does_not_print_traceback(self):
        with patch('builtins.input', side_effect=EOFError), redirect_stderr(io.StringIO()) as output:
            self.assertEqual(launcher.main(['--provider', 'doubao']), 1)
        self.run.assert_not_called()
        self.assertNotIn('Traceback', output.getvalue())

    def test_empty_secret_is_rejected_without_modifying_environment(self):
        with patch('builtins.input', return_value='example-model'), \
                patch.object(launcher.getpass, 'getpass', return_value=' '), \
                redirect_stderr(io.StringIO()) as output:
            self.assertEqual(launcher.main(['--provider', 'gemini']), 1)
        self.run.assert_not_called()
        self.assertIn('GEMINI_API_KEY 不能为空', output.getvalue())
        self.assertNotIn('GEMINI_MODEL', os.environ)

    def test_python_version_guard_does_not_start_a_child(self):
        with patch.object(launcher.sys, 'version_info', (3, 9, 0)), redirect_stderr(io.StringIO()) as output:
            self.assertEqual(launcher.main([]), 1)
        self.run.assert_not_called()
        self.assertIn('3.10', output.getvalue())


if __name__ == '__main__':
    unittest.main()
