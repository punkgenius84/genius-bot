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
* **Airdrop and giveaway scams** — "claim your free airdrop" with a link or a "DM me",
  "connect/validate your wallet" bait, and "send 100 XRP, get 200 back" giveaways.
  Handled like a seed-phrase request, and bot.py can also ban a brand-new member who posts one.
  Ordinary airdrop talk ("when is the Flare airdrop?", "beware of fake airdrop links") is ignored.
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

# --- Wallet buyers -------------------------------------------------------------
# "Anyone who can get me a wallet that have plenty transactions i will pay him 3SOL" and
# "paying any amount for an empty wallet that reached 3 months". The buyer describes the wallet
# by its history or age (what airdrop farmers and launderers want) and offers to pay for it.
_WALLET_OR_ACCOUNT = r"\b(?:wallets?|accounts?|addresses|address|acc(?:t|ts)?)\b"
_HISTORY = (r"(?:transactions?|txn?s?|tx\s+history|history|activity|on-?chain|volume|interactions?|"
            r"\d+\s*\+?\s*(?:months?|mo|years?|yrs?|weeks?)|months?|years?\s+old|age)")
_OLD = r"(?:empty|old|aged|dormant|unused|inactive|used)"
_BUY_VERB = (r"\b(?:buy(?:ing)?|purchas(?:e|ing)|get\s+me|find\s+me|sell\s+me|need|want|looking\s+for|"
             r"wtb|acquir(?:e|ing)|pay(?:ing)?\s+for|collect(?:ing)?|(?:who|anyone|any1|anybody)\s+(?:has|have|got))\b")
_PAY_SIGNAL = re.compile(
    r"(?i)\bpay(?:ing|s)?\b|\bany\s+amount\b|\bcash\b|\d+(?:\.\d+)?\s*(?:sol|xrp|eth|usdt|usdc|bnb|btc|usd|dollars?|bucks)\b|"
    r"\d\s*\$|\$\s?\d|\bwtb\b|\bwill\s+buy\b|\bgoing\s+to\s+buy\b|\bi(?:'?m|\s+am)\s+buying\b|\bdm\s+me\b|\bdm\s*$|"
    r"\binbox\s+me\b|\bhit\s+me\s+up\b|\bprice\b")
WALLET_BUYER_PATTERNS = (
    # "get me a wallet that have plenty transactions", "buying wallets with 6 months history"
    re.compile(rf"(?i){_BUY_VERB}[^.!?\n]{{0,25}}{_WALLET_OR_ACCOUNT}[^.!?\n]{{0,15}}"
               rf"\b(?:with|that\s+ha(?:ve|s|d)|having|which\s+ha(?:ve|s))\b[^.!?\n]{{0,25}}\b{_HISTORY}\b"),
    # "i will pay him 3SOL an empty wallet", "paying any amount for old wallets", "I'll pay 2 SOL for your wallet"
    re.compile(rf"(?i)\b(?:pay(?:ing)?|offer(?:ing)?)\b[^.!?\n]{{0,30}}\b(?:for\s+(?:your|ur|their|someone'?s|any|(?:an?\s+|the\s+)?{_OLD})"
               rf"|(?:an?\s+)?{_OLD})\b[^.!?\n]{{0,20}}{_WALLET_OR_ACCOUNT}"),
    # "need aged wallets 3+ months, will pay 3SOL", "looking for old empty wallets"
    re.compile(rf"(?i){_BUY_VERB}[^.!?\n]{{0,15}}\b{_OLD}\b[^.!?\n]{{0,15}}{_WALLET_OR_ACCOUNT}"),
    # "an empty wallet that have reach 3 months or more", "buying wallets older than 6 months"
    re.compile(rf"(?i)(?:{_BUY_VERB}|\b{_OLD}\b)[^.!?\n]{{0,40}}{_WALLET_OR_ACCOUNT}[^.!?\n]{{0,25}}\b(?:reach(?:ed)?|over|older\s+than|at\s+least|aged|minimum|min)\b"
               rf"[^.!?\n]{{0,12}}\b\d+\s*\+?\s*(?:months?|mo|years?|yrs?|weeks?)\b"),
)
# Someone retelling an offer they got ("a guy DMed me offering 3 SOL for my old wallet") is a warning.
_REPORTED_OFFER = re.compile(
    r"(?i)\b(?:someone|somebody|a\s+guy|this\s+guy|some\s+guy|a\s+dude|some\s+dude|scammer|a\s+bot|an?\s+account|a\s+person|a\s+member)\s+"
    r"(?:just\s+|literally\s+|keeps?\s+)?(?:dm'?d|dmed|dms|messaged|texted|asked|offered|wants?|tried|is\s+(?:trying|offering|asking))\b"
    r"|\b(?:got|getting|received)\s+(?:a|an|this|these|some)?\s*(?:dm|message|offer)s?\b|\boffered\s+(?:me|us)\b")


# Hardware wallets, leather wallets and tax talk ("hold it in your wallet 12 months to pay less tax") aren't wallet buying.
_HARDWARE_OR_LEATHER = re.compile(
    r"(?i)\b(?:(?<!xrp )(?<!xrpl )ledger(?!\s+(?:accounts?|address(?:es)?|wallets?\s+with))|trezor|tangem|ellipal|keystone|safepal|bitbox|coldcard|hardware|device|nano\s+[sx]|leather|physical)\b")
_TAX_TALK = re.compile(r"(?i)\b(?:tax(?:es)?|capital\s+gains?|irs|long[- ]term|short[- ]term|cost\s+basis|holding\s+period)\b")


def wallet_buyer_offer(text: str) -> bool:
    """True when the message offers to pay for someone else's wallet or account because of its history or age."""
    if not text or SCAM_WARNING.search(text) or _REPORTED_OFFER.search(text) or _HARDWARE_OR_LEATHER.search(text) or _TAX_TALK.search(text):
        return False
    for pattern in WALLET_BUYER_PATTERNS:
        for match in pattern.finditer(text):
            if NEGATION.search(text[max(0, match.start() - 40):match.start()] + match.group(0)):
                continue
            # A buyer always comes with a payment or contact; "I need a wallet with transaction export" doesn't.
            if _PAY_SIGNAL.search(text):
                return True
    return False


# --- Airdrop / giveaway scam patterns ---------------------------------------
# A lure alone is just talk about airdrops. A scam pairs the lure with somewhere to go
# (a link, an invite, "DM me", Telegram/WhatsApp) or with a "send X, get 2X back" offer.
_COIN = (r"(?:xrp|flr|sgb|eth|ether|btc|bitcoin|sol|usdt|usdc|rlusd|bnb|doge|ada|xlm|hbar|pepe|shib|"
         r"tokens?|coins?|crypto|nfts?|rewards?|allocations?|bonus|usd|\$\d[\d,]*)")
AIRDROP_LURES = [
    # "claim your airdrop", "claim free XRP", "claim your $500 bonus", "airdrop ... claim now"
    re.compile(r"(?i)\bclaim(?:ing|ed)?\b[^.!?\n]{0,40}\b(?:airdrops?|free|giveaway|" + _COIN + r")\b"),
    re.compile(r"(?i)\b(?:airdrops?|giveaway)\b[^.!?\n]{0,40}\bclaim\b"),
    re.compile(r"(?i)\b(?:to|and|now|here)\s+claim\b|\bclaim\s+(?:here|now|below|it|yours|at|via|today|before|fast)\b"),
    # "free XRP", "free $500 airdrop", "giveaway of 50,000 XRP"
    re.compile(r"(?i)\bfree\s+(?:\$?\d[\d,.]*\s*[kmb]?\s*)?(?:airdrops?|" + _COIN + r")\b"),
    re.compile(r"(?i)\bgiveaway\b[^.!?\n]{0,30}\b(?:\d[\d,.]*\s*[kmb]?\s*)" + _COIN + r"\b"),
    re.compile(r"(?i)\bgiv(?:e|es|ing)\s+away\b[^.!?\n]{0,30}\b(?:\d[\d,.]*\s*[kmb]?\s*)?" + _COIN + r"\b"),
    # "airdrop is live", "airdrop now open", "airdrop has started", "official airdrop"
    re.compile(r"(?i)\b(?:airdrops?|giveaway|distribution)\s+(?:is\s+|are\s+|has\s+|now\s+)*"
               r"(?:live|open|started|available|ending|ends\s+soon|launched)\b"),
    re.compile(r"(?i)\b(?:official|exclusive|surprise|limited|massive|huge|biggest)\s+(?:\w+\s+){0,2}airdrops?\b"),
    # "you are eligible for the airdrop", "your wallet qualifies"
    re.compile(r"(?i)\b(?:you(?:'re|\s+are)?|ur|your\s+wallet|wallets?)\s+(?:\w+\s+){0,2}"
               r"(?:eligible|qualif(?:y|ied|ies)|selected|whitelisted|chosen)\b"),
    # wallet-connect bait and fake "fixes"
    re.compile(r"(?i)\b(?:connect|link|sync|validate|verify|rectify|restore|unlock|migrate|whitelist|authorize)"
               r"\s+(?:your|ur|yr|the)\s+(?:\w+\s+)?wallets?\b"),
    re.compile(r"(?i)\bwallet\s*connect\b|\bwalletconnect\b"),
    # "first 500 people", "only 24 hours left" next to an airdrop/free offer
    re.compile(r"(?i)\b(?:first|only)\s+\d+\s+(?:people|users|members|wallets|participants)\b"),
]
# These lures only count next to an airdrop, free-crypto or reward word.
_WEAK_LURES = (AIRDROP_LURES[-1], next(p for p in AIRDROP_LURES if "eligible" in p.pattern),
               next(p for p in AIRDROP_LURES if "yours" in p.pattern))
_AIRDROP_CONTEXT = re.compile(r"(?i)(?:airdrop|giveaway|free\s|reward|bonus)|\b" + _COIN + r"\b")
# "double your XRP", "send 100 XRP and receive 200", "send any amount, get 2x back"
DOUBLE_YOUR = re.compile(r"(?i)\b(?:double|2x|triple|3x)\s+(?:your|ur)\s+(?:\w+\s+)?" + _COIN + r"\b")
SEND_TO_GET = re.compile(
    r"(?i)\bsend\b(?P<give>[^.!?\n]{0,40}?)\b(?:and|&|to)?\s*(?:you'?ll\s+|we'?ll\s+|we\s+)?"
    r"(?:get|receive|recieve|send)\b(?P<take>[^.!?\n]{0,30})")
_MULTIPLIER = re.compile(r"(?i)\b(?:double|2x|3x|x2|x3|twice|triple|\d+\s*x)\b")
_GIVEAWAY_WORD = re.compile(r"(?i)\b(?:giveaways?|airdrops?|promo(?:tion)?|event|celebrat\w*|official)\b")
_AMOUNT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([kmb])?\b", re.I)


def _amount(text: str) -> float | None:
    match = _AMOUNT.search(text)
    if not match:
        return None
    value = float(match.group(1).replace(",", ""))
    return value * {"k": 1e3, "m": 1e6, "b": 1e9}.get((match.group(2) or "").lower(), 1)


def _send_to_get_more(text: str) -> bool:
    """'Send 100 XRP, receive 200' or 'send any amount and get 2x back', with crypto in the send part."""
    if DOUBLE_YOUR.search(text):
        return True
    for match in SEND_TO_GET.finditer(text):
        give, take = match.group("give"), match.group("take")
        if not re.search(r"(?i)\b" + _COIN + r"\b|\bany\s+amount\b", give):
            continue
        if NEGATION.search(text[max(0, match.start() - 40):match.start()]):
            continue
        if _MULTIPLIER.search(take) or (re.search(r"(?i)\bback\b", take) and _GIVEAWAY_WORD.search(text)):
            return True
        sent, got = _amount(give), _amount(take)
        if sent and got and got > sent:
            return True
    return False


LINK = re.compile(
    r"(?i)(?:https?://|www\.|\bdiscord(?:app)?\.(?:gg|com)/invite/|\bdiscord\.gg/|\bt\.me/|\bwa\.me/|\bbit\.ly/|"
    r"\b[a-z0-9][a-z0-9-]{1,62}\.(?:com|io|org|net|xyz|app|site|online|live|claims?|finance|top|club|pro|"
    r"link|gift|fun|info|co|me|gg|cc|vip|tech|network|exchange|foundation|dev|ai|eu|us)(?:/|\b))")
CONTACT = re.compile(
    r"(?i)\b(?:dm\s+(?:me|us)|message\s+(?:me|us)|inbox\s+(?:me|us)|pm\s+(?:me|us)|check\s+(?:my|your|ur)\s+dms?|"
    r"(?:in|via|on)\s+(?:telegram|whatsapp|signal)|telegram|whatsapp|open\s+a\s+(?:support\s+)?ticket|"
    r"contact\s+(?:support|the\s+admin|admin)|click\s+(?:the\s+)?(?:link|here|below|button)|link\s+(?:below|in\s+(?:my\s+)?bio))\b")
MASS_PING = re.compile(r"@(?:everyone|here)\b")
# Members warning about or asking about scams: "beware of fake airdrop links", "is this airdrop legit?"
SCAM_WARNING = re.compile(
    r"(?i)\b(?:beware|watch\s+out|be\s+careful|psa|heads\s+up|fake|deepfaked?|phishing|phish|"
    r"scams?\s+(?:alert|warning|link|site|going\s+around)|don'?t\s+(?:click|connect|sign|fall|open)|"
    r"do\s+not\s+(?:click|connect|sign|open)|never\s+(?:click|connect|sign|open)|reported|report\s+(?:it|them|this))\b")
# A member checking a link they were sent: "is this airdrop legit? https://..."
SCAM_CHECK = re.compile(
    r"(?i)\b(?:is|are)\s+(?:this|that|these|those|it|they)\s+(?:\w+\s+){0,3}(?:legit|real|safe|a\s+scam|scams?)\b"
    r"|\bshould\s+i\s+(?:click|connect|trust|claim)\b|\banyone\s+(?:know|heard)\s+(?:if|about|of)\b")
# Domains whose links don't count as a scam destination (official sites people share in normal talk).
TRUSTED_LINK_DOMAINS = frozenset({
    "xrpl.org", "ripple.com", "xaman.app", "flare.network", "songbird-explorer.flare.network",
    "xrpscan.com", "bithomp.com", "livenet.xrpl.org", "youtube.com", "youtu.be", "x.com", "twitter.com",
    "reddit.com", "github.com", "coinmarketcap.com", "coingecko.com", "tradingview.com",
})
_URL_HOST = re.compile(r"(?i)(?:https?://)?(?:www\.)?((?:[a-z0-9-]+\.)+[a-z]{2,})")


def _untrusted_link(text: str) -> bool:
    """True when the message has a link, invite or domain that isn't on the trusted list."""
    for match in LINK.finditer(text):
        host_match = _URL_HOST.match(text, match.start())
        host = (host_match.group(1).lower() if host_match else "")
        if host and any(host == d or host.endswith("." + d) for d in TRUSTED_LINK_DOMAINS):
            continue
        return True
    return False


def airdrop_scam_reason(text: str) -> str:
    """Why a message looks like an airdrop/giveaway scam, or "" when it doesn't."""
    if not text:
        return ""
    if SCAM_WARNING.search(text) and not MASS_PING.search(text):
        return ""
    if _send_to_get_more(text):
        return "send-X-get-more giveaway"
    lure = next((p for p in AIRDROP_LURES if p.search(text)), None)
    if lure is None:
        return ""
    match = lure.search(text)
    if NEGATION.search(text[max(0, match.start() - 40):match.start()]):
        return ""
    # A "first 100 people" or "you're eligible" line only counts next to an airdrop/free/claim word.
    weak = lure in _WEAK_LURES
    if weak and not _AIRDROP_CONTEXT.search(text):
        return ""
    if _untrusted_link(text):
        return "airdrop/claim lure with a link"
    if CONTACT.search(text):
        return "airdrop/claim lure with a DM or off-server contact"
    if MASS_PING.search(text):
        return "airdrop/claim lure with @everyone/@here"
    return ""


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
            # "selling my used Ledger wallet" is a device for sale, not someone's wallet history.
            if category == "wallet_or_account_trade" and _HARDWARE_OR_LEATHER.search(match.group(0) + text[match.end():match.end() + 20]):
                continue
            seen.add(category)
            # A member asking whether something is safe gets the same safety note, but a
            # lower-priority moderator alert than an actual offer or request.
            level = "medium" if asking and severity == "high" and category != "seed_or_key_request" else severity
            result.findings.append(Finding("solicitation", category, level,
                                           "question" if asking and level == "medium" else ""))
            break
    if "wallet_or_account_trade" not in seen and wallet_buyer_offer(text):
        seen.add("wallet_or_account_trade")
        level = "medium" if asking else "high"
        result.findings.append(Finding("solicitation", "wallet_or_account_trade", level,
                                       "question" if asking else "wallet buyer"))
    scam = airdrop_scam_reason(text)
    if scam:
        asking = asking or bool(SCAM_CHECK.search(text))
        # "Is this airdrop link legit? https://..." is a member checking, not a scammer: keep the
        # message up for moderators to judge and never ban for it.
        level = "medium" if asking else "high"
        result.findings.append(Finding("solicitation", "airdrop_scam", level, "question" if asking else scam))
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
    "airdrop_scam": "Airdrop / giveaway scam (claim link, wallet-connect bait or send-to-get-more)",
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


AIRDROP_PUBLIC_WARNING = (
    "🛡️ A message was removed by Genius Bot.\n"
    "🛡️ **Safety note from Genius Bot:** that message advertised an airdrop or giveaway. Real airdrops never ask you to click a link from a stranger, connect or \"validate\" your wallet on a "
    "site, DM anyone, or send crypto first to get more back. Those links drain wallets. Check airdrops only "
    "on the project's official site or app. Learn more: `/genius airdrop scam`. Moderators have been notified."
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
    "airdrop_scam": (
        "Your message looked like an airdrop or giveaway scam: a \"claim\" or \"free crypto\" offer with a link, "
        "a DM or Telegram contact, wallet-connect bait, or \"send crypto to get more back\". Those are how "
        "wallets get drained, and posting them isn't allowed here. If someone sent you a link like that, don't open it. "
        "Learn more: `/genius airdrop scam`."),
}


BANNED_TAIL = ("\n\nYou have also been banned from the server for posting it. "
               "If this was a mistake, contact the server owner.")


def solicitation_dm(categories, guild: str, deleted: bool, banned: bool = False) -> str:
    """Category-specific private warning for the author of a flagged message (no secrets included)."""
    action = "your message was removed" if deleted else "your message was left up and sent to moderators"
    parts = [SOLICITATION_DMS[c] for c in categories if c in SOLICITATION_DMS]
    if not parts:
        parts = ["Your message touched on wallet secrets or wallet/account trading, which can put members at risk."]
    tail = BANNED_TAIL if banned else _DM_TAIL
    return (_DM_HEAD.format(guild=guild, action=action) + "\n\n".join(parts) + tail)[:1990]


AIRDROP_CHECK_REPLY = (
    "🛡️ **Safety note from Genius Bot:** don't open that link or connect a wallet to it. Real airdrops never "
    "come from a stranger's link, a DM, or a \"send crypto to get more\" offer. Check airdrops only on the "
    "project's official site or app. Learn more: `/genius airdrop scam`. Moderators have been notified."
)


def public_warning(categories, deleted: bool) -> str:
    """Channel note after a flagged message: airdrop scams get their own wording."""
    if "airdrop_scam" in categories:
        return AIRDROP_PUBLIC_WARNING if deleted else AIRDROP_CHECK_REPLY
    return ("🛡️ A message was removed by Genius Bot.\n" + PUBLIC_WARNING) if deleted else PUBLIC_WARNING
