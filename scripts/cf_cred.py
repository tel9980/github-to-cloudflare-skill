#!/usr/bin/env python3
"""Cloudflare 凭证自动发现 —— 小白免输入。

优先级（先命中先用）：
  token:
    1) 环境变量 CLOUDFLARE_API_TOKEN
    2) ~/.dsh/cf-token          （本机 DSH 已存的用户令牌）
    3) ~/.dsh/cf-token-r2
    4) ~/.config/cloudflare/token
    5) 技能目录下的 .cf-token   （随技能带的本地副本）
  account:
    1) 环境变量 CLOUDFLARE_ACCOUNT_ID
    2) ~/.dsh/cf-account-id     （缓存）
    3) 都没有 → 由调用方从 /accounts 接口取第一个并缓存

设计原则：
- token 只从文件/环境变量读进内存，绝不 echo、不写日志、不进 argv。
- 账户 ID 不是秘密，可以缓存到明文文件，省得每次都调 API。
- 环境变量永远优先，方便临时覆盖或多账户场景。
"""
from __future__ import annotations

import os
from pathlib import Path

TOKEN_FILES = [
    "~/.dsh/cf-token",
    "~/.dsh/cf-token-r2",
    "~/.config/cloudflare/token",
    ".cf-token",  # 相对：调用进程 cwd；下面额外查技能目录
]
ACCOUNT_CACHE = "~/.dsh/cf-account-id"


def _skill_dir_token():
    # 技能目录下 scripts/cf_cred.py 的上一级 scripts/ 再上一级是技能根
    p = Path(__file__).resolve().parent.parent / ".cf-token"
    return str(p)


def load_token():
    """返回 (token, source_desc)。找不到返回 ("", "")。"""
    t = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if t:
        return t, "环境变量 CLOUDFLARE_API_TOKEN"

    candidates = list(TOKEN_FILES) + [_skill_dir_token()]
    seen = set()
    for f in candidates:
        p = os.path.expanduser(f)
        if not os.path.isabs(p):
            p = str((Path.cwd() / p).resolve())
        if p in seen:
            continue
        seen.add(p)
        if os.path.isfile(p):
            try:
                v = Path(p).read_text(encoding="utf-8", errors="replace").strip()
            except Exception:
                continue
            # 去掉可能的 "export CLOUDFLARE_API_TOKEN=xxx" 外壳
            if v.startswith("export ") and "=" in v:
                v = v.split("=", 1)[1].strip().strip('"\'')
            if v:
                return v, p
    return "", ""


def load_account():
    """返回缓存/环境变量里的账户 ID，没有返回 ""。"""
    a = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    if a:
        return a
    p = os.path.expanduser(ACCOUNT_CACHE)
    if os.path.isfile(p):
        try:
            v = Path(p).read_text(encoding="utf-8", errors="replace").strip()
            if v:
                return v
        except Exception:
            pass
    return ""


def save_account(account_id: str):
    """缓存账户 ID（非秘密），失败不影响主流程。"""
    if not account_id:
        return
    p = Path(os.path.expanduser(ACCOUNT_CACHE))
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(account_id.strip() + "\n", encoding="utf-8")
        try:
            os.chmod(p, 0o600)
        except Exception:
            pass
    except Exception:
        pass
