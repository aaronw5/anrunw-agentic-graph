"""Patterns of passwords, keys and tokens. Used by the hourly commit and by the leak test of this repository."""
import re
SECRET = [(n, re.compile(p)) for n, p in {
    'private key': rb'-----BEGIN (?:[A-Z]+ )*PRIVATE KEY', 'AWS key': rb'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b', 'GitHub token': rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})',
    'GitLab token': rb'\bglpat-[A-Za-z0-9_-]{18,}', 'API key': rb'\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}', 'Slack token': rb'\bxox[abprs]-[A-Za-z0-9-]{10,}',
    'Hugging Face token': rb'\bhf_[A-Za-z0-9]{30,}', 'Google key': rb'\bAIza[0-9A-Za-z_-]{35}', 'signed token': rb'\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.',
    'cluster access': rb'(?:client-key-data|client-certificate-data|id-token|refresh-token):\s*\S{20,}',
    'password in an address': rb'\b[a-z][a-z0-9+.-]{2,12}://[^\s/:@"\'<>{}$]{1,60}:[^\s/@"\'<>{}$]{4,}@', 'bearer token': rb'(?i)authorization["\']?\s*[:=]\s*["\']?(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]{16,}',
    'password or key': rb'(?i)\b(?:password|passwd|api_?key|secret_?key|access_?token|auth_?token|client_?secret)["\']?\s*[:=]\s*["\'][^"\'\s{}$<>]{8,}["\']'}.items()]


def secret(b): return [n for n, p in SECRET if p.search(b)]


def hidden(text):
    """A text without anything that looks like a password or key"""
    b = text.encode(errors='replace')
    for n, p in SECRET: b = p.sub(b'(left out: looks like a key)', b)
    return b.decode(errors='replace')
