#!/usr/bin/env python3
"""Prompt for optional provider configuration and launch the local companion.

Secrets are held only in the environment copied for the child process. Nothing
is written to disk or added to this process's environment.
"""
from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path
import subprocess
import sys
import warnings

if __package__:
    from .serve_companion import ENV_NAMES
else:
    from serve_companion import ENV_NAMES


class LaunchError(Exception):
    pass


def prepare_environment(provider: str, check: bool = False) -> dict[str, str]:
    child_environment = dict(os.environ)
    if provider == 'preview' or check:
        return child_environment
    key_name, model_name = ENV_NAMES[provider]
    if not child_environment.get(model_name, '').strip():
        model = input(f'请输入 {model_name}（平台控制台中的模型或接入点 ID）：').strip()
        if not model:
            raise LaunchError(f'{model_name} 不能为空。')
        child_environment[model_name] = model
    if not child_environment.get(key_name, '').strip():
        try:
            with warnings.catch_warnings():
                # getpass warns before falling back to echoed stdin. Turning the
                # warning into an exception prevents that insecure fallback.
                warnings.simplefilter('error', getpass.GetPassWarning)
                key = getpass.getpass(f'请输入 {key_name}（输入不会显示）：').strip()
        except (getpass.GetPassWarning, OSError):
            raise LaunchError('当前终端无法隐藏密钥输入。请在支持隐藏输入的交互终端运行，'
                              f'或预先设置 {key_name} 环境变量后重试。') from None
        if not key:
            raise LaunchError(f'{key_name} 不能为空。')
        child_environment[key_name] = key
    return child_environment


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < (3, 10):
        print('需要 Python 3.10 或更新版本。', file=sys.stderr)
        return 1
    parser = argparse.ArgumentParser(description='启动本地宠物聊天页；缺少在线配置时交互输入，不修改官方客户端。')
    parser.add_argument('--provider', choices=['preview', *ENV_NAMES], default='preview')
    parser.add_argument('--port', type=int, default=0, help='本机端口；默认自动选择可用端口')
    browser_options = parser.add_mutually_exclusive_group()
    browser_options.add_argument('--no-browser', action='store_true', help='不自动打开浏览器')
    browser_options.add_argument('--open', action='store_true', help='自动打开浏览器（默认行为，兼容已有命令）')
    parser.add_argument('--check', action='store_true', help='只检查已有环境配置，不提示输入或启动服务')
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error('--port 必须在 0 至 65535 之间')
    try:
        child_environment = prepare_environment(args.provider, args.check)
        command = [sys.executable, str(Path(__file__).with_name('serve_companion.py')),
                   '--provider', args.provider, '--port', str(args.port)]
        if args.check:
            command.append('--check')
        elif not args.no_browser:
            command.append('--open')
        result = subprocess.run(command, env=child_environment, check=False)
        return result.returncode
    except KeyboardInterrupt:
        print('\n已取消启动或停止服务。', file=sys.stderr)
        return 130
    except EOFError:
        print('未收到完整输入。请在交互终端运行，或先设置对应环境变量。', file=sys.stderr)
        return 1
    except LaunchError as error:
        print(str(error), file=sys.stderr)
        return 1
    except OSError:
        print('无法启动 Python 后端，请检查 Python 安装与项目文件是否完整。', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
