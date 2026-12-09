"""Security monitor for Wayne's World After Dark.

Pure detection logic (no Discord imports) so it can be unit-tested. bot.py calls
`scan_message()` on every guild message and acts on the result.

Two kinds of findings:

* **Exposed secrets** — text that looks like a real recovery phrase, XRPL family seed,
  Xaman secret numbers, extended private key, WIF key, or a labeled raw private key.
  The bot deletes the message (if it has Manage Messages), tells the author privately
  that the wallet must be treated as compromised, and alerts moderators WITHOUT the secret.
* **Risky solicitations** — buying/selling wallets or accounts, "aged" wallets, asking
  for someone's seed or private key, renting/sharing wallet or exchange access,
  KYC'd accounts for sale, and sybil/airdrop-farm recruitment. The bot posts a short
  public safety note (rate-limited) and alerts moderators with a redacted excerpt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

WORDLIST_PATH = Path(__file__).with_name("bip39_english.txt")


def _load_wordlist() -> frozenset[str]:
    try:
        words = [w.strip() for w in WORDLIST_PATH.read_text(encoding="utf-8").splitlines() if w.strip()]
    except OSError:
        return frozenset()
    return frozenset(words)


BIP39_WORDS = _load_wordlist()

# --- Secret patterns -------------------------------------------------------
B58 = "1-9A-HJ-NP-Za-km-z"
XRPL_FAMILY_SEED = re.compile(rf"(?<![{B58}])s[{B58}]{{28,30}}(?![{B58}])")  # e.g. sn..., sEd...
EXTENDED_PRIVATE_KEY = re.compile(rf"\b[xyzt]prv[{B58}]{{100,112}}\b")
WIF_PRIVATE_KEY = re.compile(rf"(?<![{B58}])[5KL][{B58}]{{50,51}}(?![{B58}])")
RAW_HEX_KEY = re.compile(r"\b(?:0x)?[0-9a-fA-F]{64}\b")
KEY_CONTEXT = re.compile(r"(?i)\b(private\s*key|priv\s*key|secret\s*key|secret|privkey|pk)\b")
# Xaman / XUMM "secret numbers": 8 groups of 6 digits.
XAMAN_SECRET_NUMBERS = re.compile(r"(?:\b\d{6}\b[\s,;\-]*){8}")

# --- Solicitation patterns ---------------------------------------------------
# Things nobody legitimate ever needs from you.
_SECRET_NOUN = (
    r"\b(?:(?:seed|mnemonic)(?:\s*(?:phrase|words|numbers|key))?s?"
    r"|(?:recovery|secret|backup)\s*(?:phrase|words|numbers|seed)s?"
    r"|pass\s*phrase|25th\s+word|13th\s+word|private\s*keys?|priv\s*keys?|secret\s+key"
    r"|(?:wallet|ledger|trezor|xaman|metamask)\s+(?:pin|password)|2fa\s+(?:code|backup)|backup\s+codes?"
    r"|authenticator\s+code|verification\s+code)\b"
)
_WALLETISH = r"(?:wallets?|accounts?|addresses|address|acc(?:t|ts)?|seed\s*phrases?|keys?)"
SOLICITATION_PATTERNS: list[tuple[str, str, re.Pattern]] = [
    ("seed_or_key_request", "high", re.compile(
        r"(?i)(?:"
        # "send me your seed phrase", "share your private key", "type your secret numbers"
        r"\b(?:send|share|give|dm|tell|show|paste|type|enter|verify|import|provide|post|drop|read)\b[^.!?\n]{0,25}"
        r"\b(?:your|ur|yr|the)\b[^.!?\n]{0,15}" + _SECRET_NOUN +
        # "what's your passphrase", "whats ur seed", "what is your 2fa code"
        r"|\bwhat(?:'?s|\s+is|\s+are)\s+(?:your|ur|yr|the)\b[^.!?\n]{0,15}" + _SECRET_NOUN +
        # "I need your recovery phrase", "can I get your private key", "let me see your seed"
        r"|\b(?:need|want|get|have|see|check)\s+(?:your|ur|yr)\b[^.!?\n]{0,15}" + _SECRET_NOUN +
        r")")),
    ("wallet_or_account_trade", "high", re.compile(
        rf"(?i)\b(?:buy(?:ing)?|sell(?:ing)?|purchas(?:e|ing)|pay(?:ing)?\s+(?:you|u|cash|\$?\d+)|"
        rf"cash\s+for|wtb|wts|for\s+sale|paying)\b[^.!?\n]{{0,40}}"
        rf"\b(?:old|aged|dormant|unused|used|empty|inactive|verified|kyc(?:'?d|ed)?|funded|airdrop[- ]?eligible)\b"
        rf"[^.!?\n]{{0,20}}\b{_WALLETISH}")),
    ("wallet_or_account_trade", "high", re.compile(
        rf"(?i)\b(?:old|aged|dormant|verified|kyc(?:'?d|ed)?)\s+(?:crypto\s+|exchange\s+|eth\s+|sol\s+|xrp\s+)?"
        rf"{_WALLETISH}\b[^.!?\n]{{0,30}}\b(?:for\s+sale|wanted|buying|selling|wtb|wts|\$\d+|paying|pay\s+you)\b")),
    ("aged_account_mention", "medium", re.compile(
        r"(?i)\baged\s+(?:crypto\s+|exchange\s+|eth\s+|sol\s+|xrp\s+|discord\s+|twitter\s+|x\s+)?"
        r"(?:wallets?|accounts?|addresses)\b")),
    ("shared_access", "high", re.compile(
        r"(?i)\b(?:rent(?:ing)?|lend(?:ing)?|borrow(?:ing)?|share|sharing|loan(?:ing)?)\b[^.!?\n]{0,20}"
        r"\b(?:your|ur|my|a)\b[^.!?\n]{0,10}\b(?:wallet|exchange\s+account|coinbase|kraken|binance|"
        r"uphold|xaman|ledger|account)\s*(?:access|login|credentials)?\b|"
        r"\b(?:give|grant)\s+(?:me|us)\s+(?:access|login)\s+to\s+(?:your|ur)\s+(?:wallet|account)|"
        r"\badd\s+me\s+as\s+(?:a\s+)?(?:signer|co-?signer|regular\s+key)\b|\bsetregularkey\b")),
    ("sybil_recruitment", "medium", re.compile(
        r"(?i)\b(?:sybil|airdrop\s+farm(?:ing)?|farm(?:ing)?\s+(?:the\s+)?airdrops?\s+(?:with|across)\s+(?:\d+|many|multiple)\s+wallets|"
        r"multi(?:ple)?[- ]?wallet\s+farm(?:ing)?|wallet\s+farm|bulk\s+wallets|anti[- ]?detect\s+browser)\b")),
]

NEGATION = re.compile(
    r"(?i)\b(?:never|don'?t|do\s+not|doesn'?t|won'?t|will\s+not|no\s+one|nobody|not\s+to|shouldn'?t|"
    r"should\s+not|avoid|refuse)\b")
QUESTION_FORM = re.compile(
    r"(?i)^\s*(?:is\s+it|are\s+(?:these|they|those)|should\s+i|can\s+i|could\s+i|would\s+it|"
    r"what\s+(?:is|are|happens)|why\s+(?:do|would|are)|how\s+do\s+(?:i|you)\s+(?:spot|avoid|tell))\b.*\?\s*$",
    re.S)

PRIVACY_REDACT = [XRPL_FAMILY_SEED, EXTENDED_PRIVATE_KEY, WIF_PRIVATE_KEY, RAW_HEX_KEY, XAMAN_SECRET_NUMBERS]


@dataclass
class Finding:
    kind: str            # "secret" or "solicitation"
    category: str        # e.g. "recovery_phrase", "wallet_or_account_trade"
    severity: str        # "critical", "high", "medium"
    detail: str = ""


@dataclass
class ScanResult:
    findings: list[Finding] = field(default_factory=list)

    @property
    def has_secret(self) -> bool:
        return any(f.kind == "secret" for f in self.findings)

    @property
    def has_solicitation(self) -> bool:
        return any(f.kind == "solicitation" for f in self.findings)

    @property
    def categories(self) -> list[str]:
        return sorted({f.category for f in self.findings})

    @property
    def top_severity(self) -> str:
        order = {"critical": 3, "high": 2, "medium": 1}
        return max((f.severity for f in self.findings), key=lambda s: order.get(s, 0), default="")


def _bip39_run_length(text: str) -> int:
    """Longest run of consecutive BIP39 words (numbering like '1.' or '12)' is ignored)."""
    if not BIP39_WORDS:
        return 0
    tokens = re.findall(r"[A-Za-z]+|\d+[.)]?", text)
    best = run = 0
    for token in tokens:
        if re.fullmatch(r"\d+[.)]?", token):
            continue  # numbered lists: "1. abandon 2. ability ..."
        if token.lower() in BIP39_WORDS:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def looks_like_recovery_phrase(text: str) -> bool:
    """12+ consecutive BIP39 words in a message that is mostly those words.

    Ordinary sentences rarely string 12 wordlist words together without a single
    non-list word ("the", "is", "to", "you" and most pronouns are NOT in the list).
    """
    run = _bip39_run_length(text)
    if run < 12:
        return False
    words = re.findall(r"[A-Za-z]+", text)
    in_list = sum(1 for w in words if w.lower() in BIP39_WORDS)
    return in_list / max(1, len(words)) >= 0.6


def scan_message(text: str) -> ScanResult:
    result = ScanResult()
    if not text:
        return result
    if looks_like_recovery_phrase(text):
        result.findings.append(Finding("secret", "recovery_phrase", "critical", "12+ consecutive BIP39 words"))
    if XAMAN_SECRET_NUMBERS.search(text):
        result.findings.append(Finding("secret", "xaman_secret_numbers", "critical", "8 groups of 6 digits"))
    if XRPL_FAMILY_SEED.search(text):
        result.findings.append(Finding("secret", "xrpl_family_seed", "critical", "XRPL secret (s...)"))
    if EXTENDED_PRIVATE_KEY.search(text):
        result.findings.append(Finding("secret", "extended_private_key", "critical", "xprv/yprv/zprv"))
    if WIF_PRIVATE_KEY.search(text):
        result.findings.append(Finding("secret", "wif_private_key", "critical", "WIF private key"))
    if RAW_HEX_KEY.search(text) and KEY_CONTEXT.search(text):
        # A bare 64-hex string is usually a transaction hash; only flag when labeled as a key.
        result.findings.append(Finding("secret", "raw_private_key", "critical", "64-hex labeled as a key"))
    seen = set()
    asking = bool(QUESTION_FORM.search(text))
    for category, severity, pattern in SOLICITATION_PATTERNS:
        if category in seen:
            continue
        for match in pattern.finditer(text):
            # Safety advice ("never share your seed phrase") is not a solicitation.
            lead = text[max(0, match.start() - 40):match.start()] + match.group(0)
            if NEGATION.search(lead):
                continue
            seen.add(category)
            # A member asking whether something is safe gets the same safety note, but a
            # lower-priority moderator alert than an actual offer or request.
            level = "medium" if asking and severity == "high" and category != "seed_or_key_request" else severity
            result.findings.append(Finding("solicitation", category, level,
                                           "question" if asking and level == "medium" else ""))
            break
    # A mention of "aged accounts" inside an actual trade offer is already covered.
    if "wallet_or_account_trade" in seen:
        result.findings = [f for f in result.findings if f.category != "aged_account_mention"]
    return result


def redact(text: str, limit: int = 300) -> str:
    """Excerpt safe to show moderators: secrets and long BIP39 runs are masked."""
    out = text
    for pattern in PRIVACY_REDACT:
        out = pattern.sub("[REDACTED]", out)
    if BIP39_WORDS:
        def mask_run(match: re.Match) -> str:
            return "[REDACTED PHRASE]" if _bip39_run_length(match.group(0)) >= 8 else match.group(0)
        out = re.sub(r"(?:\b[A-Za-z]+\b[\s,.;:\d)]*){8,}", mask_run, out)
    out = re.sub(r"\s+", " ", out).strip()
    return out[:limit] + ("…" if len(out) > limit else "")


CATEGORY_LABELS = {
    "recovery_phrase": "Possible recovery (seed) phrase posted",
    "xaman_secret_numbers": "Possible Xaman secret numbers posted",
    "xrpl_family_seed": "Possible XRPL secret/family seed posted",
    "extended_private_key": "Possible extended private key posted",
    "wif_private_key": "Possible private key (WIF) posted",
    "raw_private_key": "Possible raw private key posted",
    "seed_or_key_request": "Request for someone's seed phrase / private key",
    "wallet_or_account_trade": "Buying/selling wallets or accounts",
    "aged_account_mention": "Aged wallet/account mention",
    "shared_access": "Shared/rented wallet or account access",
    "sybil_recruitment": "Sybil / multi-wallet airdrop farming",
}

PUBLIC_WARNING = (
    "🛡️ **Safety note from Genius Bot:** never sell, rent, or share a wallet, a seed phrase, a private key, "
    "or exchange-account access — and never type a seed phrase anywhere someone asks for it. "
    "\"Cash for your old wallet\" offers are used for airdrop (sybil) fraud, money laundering, and wallet "
    "drains, and the account's history stays tied to you. Learn more: `/genius aged wallet`. "
    "Moderators have been notified."
)

SECRET_DM = (
    "🚨 **Genius Bot removed a message you posted in {guild}** because it looked like a wallet secret "
    "({label}). Anyone who saw it — or any bot or scraper that read the channel — may be able to take your funds.\n\n"
    "**Do this now:**\n"
    "1. Create a **new** wallet with a **new** recovery phrase (on a device you trust).\n"
    "2. Move everything from the exposed wallet to the new one immediately. On the XRP Ledger, also check for "
    "any `SetRegularKey` or signer list you didn't add.\n"
    "3. Never reuse the exposed phrase or key. Don't paste secrets into Discord, DMs, websites, or AI chats.\n\n"
    "No moderator or bot will ever ask for your seed phrase. If someone did, report them. "
    "Learn more: `/genius seed phrase`."
)


# Private DMs to the author of a flagged (non-secret) message, by category.
_DM_HEAD = "⚠️ **Genius Bot flagged a message you posted in {guild}** ({action}).\n\n"
_DM_TAIL = ("\n\nIf this was a misunderstanding (for example you were warning others), no worries — "
            "a moderator has been notified and will review it.")
SOLICITATION_DMS = {
    "seed_or_key_request": (
        "Your message asked someone for a seed phrase, recovery words, private key, PIN or password. "
        "That's the #1 way people get drained, and it isn't allowed here — no legitimate person, support "
        "agent, airdrop or 'verification' ever needs those. Don't ask for them again, even as a joke. "
        "Learn more: `/genius seed phrase`."),
    "wallet_or_account_trade": (
        "Your message was about buying or selling wallets or accounts (old, aged, verified, KYC'd or empty ones). "
        "Those deals are used for airdrop (sybil) fraud, money laundering and scams — and the seller stays tied "
        "to whatever the buyer does with that history. Buying or selling wallets/accounts isn't allowed here. "
        "Learn more: `/genius aged wallet`."),
    "aged_account_mention": (
        "Your message mentioned aged/old wallets or accounts in a way that often comes before a 'cash for your "
        "wallet' offer. If someone approached you with one, don't do it — report them to a moderator. "
        "Learn more: `/genius aged wallet`."),
    "shared_access": (
        "Your message was about sharing, renting or lending access to a wallet or account. Whoever holds the "
        "keys or login controls the funds — and anything they do is on your name. Never share access, and "
        "don't ask others to. Learn more: `/genius aged wallet`."),
    "sybil_recruitment": (
        "Your message looked like recruiting people to farm airdrops with multiple wallets (sybil farming). "
        "Projects detect and ban these wallets, and organizing it can cross into fraud. It isn't allowed here. "
        "Learn more: `/genius sybil`."),
}


def solicitation_dm(categories, guild: str, deleted: bool) -> str:
    """Category-specific private warning for the author of a flagged message (no secrets included)."""
    action = "your message was removed" if deleted else "your message was left up and sent to moderators"
    parts = [SOLICITATION_DMS[c] for c in categories if c in SOLICITATION_DMS]
    if not parts:
        parts = ["Your message touched on wallet secrets or wallet/account trading, which can put members at risk."]
    return (_DM_HEAD.format(guild=guild, action=action) + "\n\n".join(parts) + _DM_TAIL)[:1990]
